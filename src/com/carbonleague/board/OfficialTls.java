package com.carbonleague.board;

import java.io.InputStream;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;
import javax.security.auth.x500.X500Principal;

/**
 * 官网 HTTPS 校验：证书链与主机名都只接受随 APK 内置的官网 CA。
 *
 * <p>不使用系统 TrustManagerFactory / NetworkSecurityConfig / Certificate Transparency：
 * Android 17（targetSdk 37）默认启用 CT，而官网证书由内部 CA 签发、没有公共 CT 日志的 SCT；
 * 平台 TrustManager 对自建 TrustManagerFactory 可能按默认策略执行 CT 校验，导致所有官网请求握手失败。
 * 这里由 {@link PinnedTrustManager} 直接验证叶证书到内置 CA 的签名链，再由
 * {@link #verifyHostname(X509Certificate)} 校验 SAN，仍然只信任内置官网 CA，不恢复信任任意证书。</p>
 */
final class OfficialTls {
    static final String OFFICIAL_HOST = "117.72.210.134";
    /** 未携带 SNI 时，ALB 使用同一内置 CA 签发的默认证书。 */
    static final String OFFICIAL_FALLBACK_HOST = "default.domain";
    private static final int MAX_CHAIN_DEPTH = 8;
    private static final Pattern CN_PATTERN = Pattern.compile("(?:^|,)CN=([^,]+)");
    private static final ThreadLocal<String> LAST_ERROR = new ThreadLocal<>();

    private OfficialTls() {
    }

    static void recordError(String message) {
        if (message != null && message.length() > 0) LAST_ERROR.set(message);
    }

    static String takeLastError() {
        String message = LAST_ERROR.get();
        LAST_ERROR.remove();
        return message;
    }

    static X509Certificate loadCertificate(InputStream in) throws CertificateException {
        if (in == null) throw new CertificateException("missing certificate");
        java.security.cert.Certificate cert = CertificateFactory.getInstance("X.509").generateCertificate(in);
        if (!(cert instanceof X509Certificate)) {
            throw new CertificateException("not an X.509 certificate");
        }
        return (X509Certificate) cert;
    }

    static SSLSocketFactory createSocketFactory(X509Certificate pinnedCa) throws Exception {
        if (pinnedCa == null) throw new CertificateException("missing pinned CA");
        validatePinnedCa(pinnedCa);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, new TrustManager[]{new PinnedTrustManager(pinnedCa)}, new SecureRandom());
        return context.getSocketFactory();
    }

    static boolean verifyHostname(X509Certificate leaf) {
        if (leaf == null) return false;
        try {
            boolean sawSan = false;
            Collection<List<?>> sans = leaf.getSubjectAlternativeNames();
            if (sans != null) {
                for (List<?> san : sans) {
                    if (san == null || san.size() < 2) continue;
                    Object typeObj = san.get(0);
                    if (!(typeObj instanceof Integer)) continue;
                    sawSan = true;
                    String value = sanValue(san.get(1));
                    if (value == null) continue;
                    int type = (Integer) typeObj;
                    if (type == 7 && OFFICIAL_HOST.equals(value)) return true; // IP SAN
                    if (type == 2 && OFFICIAL_FALLBACK_HOST.equals(value)) return true; // DNS SAN
                }
            }
            // 证书没有 SAN 时退回精确匹配 CN（只允许上述两个固定名称）。
            if (!sawSan) return commonNameMatches(leaf);
        } catch (Exception e) {
            return false;
        }
        return false;
    }

    static void verifyChain(X509Certificate[] chain, X509Certificate pinnedCa) throws CertificateException {
        if (chain == null || chain.length == 0) throw new CertificateException("empty certificate chain");
        if (pinnedCa == null) throw new CertificateException("missing pinned CA");
        X509Certificate current = chain[0];
        if (current == null) throw new CertificateException("missing server certificate");
        current.checkValidity();
        if (current.getBasicConstraints() >= 0) {
            throw new CertificateException("server certificate must not be a CA");
        }

        Set<String> seen = new HashSet<>();
        for (int depth = 0; depth < MAX_CHAIN_DEPTH; depth++) {
            String marker = fingerprint(current);
            if (!seen.add(marker)) throw new CertificateException("certificate chain loop");
            if (current.equals(pinnedCa)) {
                throw new CertificateException("server certificate equals pinned CA");
            }

            X509Certificate issuer = null;
            if (isSignedBy(current, pinnedCa)) {
                issuer = pinnedCa;
            } else {
                for (X509Certificate candidate : chain) {
                    if (candidate == null || candidate.equals(current) || candidate.equals(pinnedCa)) {
                        continue;
                    }
                    if (candidate.getBasicConstraints() < 0) continue;
                    try {
                        candidate.checkValidity();
                    } catch (CertificateException e) {
                        continue;
                    }
                    if (!isSignedBy(current, candidate)) continue;
                    issuer = candidate;
                    break;
                }
            }
            if (issuer == null) {
                X509Certificate leaf = chain[0];
                boolean sameDn = leaf.getIssuerX500Principal().equals(pinnedCa.getSubjectX500Principal());
                boolean sigOk = false;
                if (sameDn) {
                    try {
                        leaf.verify(pinnedCa.getPublicKey());
                        sigOk = true;
                    } catch (Exception ignored) {
                        // same DN but different CA key: ALB 节点换了 CA，或中间存在代理证书。
                    }
                }
                throw new CertificateException("chain fail: leaf=" + cnOf(leaf)
                        + " issuer=" + cnOf(leaf.getIssuerX500Principal())
                        + " pinned=" + cnOf(pinnedCa)
                        + " sameDn=" + sameDn
                        + " sigOk=" + sigOk
                        + " len=" + chain.length
                        + " sans=" + sanSummary(leaf));
            }
            if (issuer.equals(pinnedCa)) return;
            current = issuer;
        }
        throw new CertificateException("certificate chain too long");
    }

    private static void validatePinnedCa(X509Certificate ca) throws Exception {
        if (ca.getBasicConstraints() < 0) {
            throw new CertificateException("pinned certificate is not a CA");
        }
        if (!ca.getSubjectX500Principal().equals(ca.getIssuerX500Principal())) {
            throw new CertificateException("pinned certificate is not self-issued");
        }
        ca.checkValidity();
        ca.verify(ca.getPublicKey());
    }

    private static boolean isSignedBy(X509Certificate cert, X509Certificate issuer) {
        if (!cert.getIssuerX500Principal().equals(issuer.getSubjectX500Principal())) return false;
        try {
            cert.verify(issuer.getPublicKey());
            return true;
        } catch (GeneralSecurityException e) {
            return false;
        }
    }

    private static String fingerprint(X509Certificate cert) throws CertificateException {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(cert.getEncoded());
            StringBuilder sb = new StringBuilder(digest.length * 2);
            for (byte b : digest) sb.append(String.format(Locale.ROOT, "%02x", b & 0xff));
            return sb.toString();
        } catch (Exception e) {
            throw new CertificateException("cannot fingerprint certificate", e);
        }
    }

    private static String sanValue(Object value) {
        if (value instanceof String) {
            return ((String) value).trim().toLowerCase(Locale.ROOT);
        }
        if (value instanceof byte[]) {
            byte[] bytes = (byte[]) value;
            if (bytes.length == 4) {
                return (bytes[0] & 0xff) + "." + (bytes[1] & 0xff) + "."
                        + (bytes[2] & 0xff) + "." + (bytes[3] & 0xff);
            }
        }
        return null;
    }

    private static boolean commonNameMatches(X509Certificate leaf) {
        String dn = leaf.getSubjectX500Principal().getName(X500Principal.RFC2253);
        Matcher matcher = CN_PATTERN.matcher(dn);
        while (matcher.find()) {
            String cn = matcher.group(1).trim().toLowerCase(Locale.ROOT);
            if (OFFICIAL_HOST.equals(cn) || OFFICIAL_FALLBACK_HOST.equals(cn)) return true;
        }
        return false;
    }

    private static String cnOf(X509Certificate cert) {
        return cnOf(cert.getSubjectX500Principal());
    }

    private static String cnOf(X500Principal principal) {
        String dn = principal.getName(X500Principal.RFC2253);
        Matcher matcher = CN_PATTERN.matcher(dn);
        if (matcher.find()) return matcher.group(1).trim();
        return dn.length() > 48 ? dn.substring(0, 48) : dn;
    }

    private static String sanSummary(X509Certificate leaf) {
        try {
            Collection<List<?>> sans = leaf.getSubjectAlternativeNames();
            if (sans == null) return "none";
            String text = sans.toString().replace(" ", "");
            return text.length() > 80 ? text.substring(0, 80) + "…" : text;
        } catch (Exception e) {
            return "err:" + e.getClass().getSimpleName();
        }
    }

    private static final class PinnedTrustManager implements X509TrustManager {
        private final X509Certificate pinnedCa;

        PinnedTrustManager(X509Certificate pinnedCa) {
            this.pinnedCa = pinnedCa;
        }

        @Override
        public void checkClientTrusted(X509Certificate[] chain, String authType) throws CertificateException {
            throw new CertificateException("client certificates are not supported");
        }

        @Override
        public void checkServerTrusted(X509Certificate[] chain, String authType) throws CertificateException {
            verifyChain(chain, pinnedCa);
        }

        @Override
        public X509Certificate[] getAcceptedIssuers() {
            return new X509Certificate[]{pinnedCa};
        }
    }
}