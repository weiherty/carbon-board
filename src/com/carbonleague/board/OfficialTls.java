package com.carbonleague.board;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.cert.Certificate;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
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
 * 官网 HTTPS 校验：证书链与主机名都只接受随 APK 内置的官网 CA/中间证书集合。
 *
 * <p>官网 117.72.210.134 当前由 Let's Encrypt GEN Y 证书链签发（叶证书 ← YE1 ← Root YE
 * ← ISRG Root X2 ← ISRG Root X1），不是 Android 系统信任库中可直接匹配的自签根。
 * 这里由 {@link PinnedTrustManager} 直接用随包内置的 Let's Encrypt 根/中间证书验证叶证书
 * 签名链，再由 {@link #verifyHostname(X509Certificate)} 精确校验 SAN（仅允许官网 IP 或
 * 同一套证书签发的 ALB 默认证书 default.domain），不信任任意证书，也不依赖系统
 * TrustManagerFactory / NetworkSecurityConfig 的 CT 策略。</p>
 */
final class OfficialTls {
    static final String OFFICIAL_HOST = "117.72.210.134";
    /** 未携带 SNI 时，ALB 使用同一套 Let's Encrypt 证书签发的默认证书。 */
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

    /**
     * 读取一个或多个 PEM 证书块。Android 的 CertificateFactory.generateCertificates
     * 对多证书 PEM 支持不一致，这里手动按 BEGIN/END 分块解析。
     */
    static List<X509Certificate> loadCertificates(InputStream in) throws Exception {
        if (in == null) throw new CertificateException("missing certificate");
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        byte[] buf = new byte[4096];
        int n;
        while ((n = in.read(buf)) > 0) bos.write(buf, 0, n);
        String pem = new String(bos.toByteArray(), StandardCharsets.US_ASCII);
        List<X509Certificate> result = new ArrayList<>();
        CertificateFactory factory = CertificateFactory.getInstance("X.509");
        int index = 0;
        while (true) {
            int begin = pem.indexOf("-----BEGIN CERTIFICATE-----", index);
            if (begin < 0) break;
            int end = pem.indexOf("-----END CERTIFICATE-----", begin);
            if (end < 0) throw new CertificateException("malformed PEM certificate");
            int endLength = "-----END CERTIFICATE-----".length();
            String block = pem.substring(begin, end + endLength);
            byte[] bytes = block.getBytes(StandardCharsets.US_ASCII);
            Certificate cert = factory.generateCertificate(new ByteArrayInputStream(bytes));
            if (!(cert instanceof X509Certificate)) {
                throw new CertificateException("not an X.509 certificate");
            }
            result.add((X509Certificate) cert);
            index = end + endLength;
        }
        if (result.isEmpty()) throw new CertificateException("no X.509 certificate found");
        return result;
    }

    static List<X509Certificate> loadPinnedAnchors(InputStream... streams) throws Exception {
        List<X509Certificate> anchors = new ArrayList<>();
        Set<String> fingerprints = new HashSet<>();
        for (InputStream in : streams) {
            if (in == null) continue;
            for (X509Certificate cert : loadCertificates(in)) {
                validatePinnedCa(cert);
                if (fingerprints.add(fingerprint(cert))) anchors.add(cert);
            }
        }
        if (anchors.isEmpty()) throw new CertificateException("missing pinned CA");
        return anchors;
    }

    static SSLSocketFactory createSocketFactory(List<X509Certificate> pinnedCas) throws Exception {
        if (pinnedCas == null || pinnedCas.isEmpty()) throw new CertificateException("missing pinned CA");
        for (X509Certificate ca : pinnedCas) validatePinnedCa(ca);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, new TrustManager[]{new PinnedTrustManager(pinnedCas)}, new SecureRandom());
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

    static void verifyChain(X509Certificate[] chain, List<X509Certificate> pinnedCas) throws CertificateException {
        if (chain == null || chain.length == 0) throw new CertificateException("empty certificate chain");
        if (pinnedCas == null || pinnedCas.isEmpty()) throw new CertificateException("missing pinned CA");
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
            if (isPinnedAnchor(current, pinnedCas)) {
                throw new CertificateException("server certificate equals pinned CA");
            }

            // 1) 当前证书由某个随包内置证书直接签发，即验证通过。
            for (X509Certificate anchor : pinnedCas) {
                if (isSignedBy(current, anchor)) return;
            }

            // 2) 否则在服务端下发的证书链中寻找下一级中间证书。
            X509Certificate issuer = null;
            for (X509Certificate candidate : chain) {
                if (candidate == null || candidate.equals(current)) continue;
                if (isPinnedAnchor(candidate, pinnedCas)) continue;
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
            if (issuer == null) {
                X509Certificate leaf = chain[0];
                StringBuilder anchorNames = new StringBuilder();
                boolean sameDn = false;
                boolean sigOk = false;
                for (X509Certificate anchor : pinnedCas) {
                    if (anchorNames.length() > 0) anchorNames.append('/');
                    anchorNames.append(cnOf(anchor));
                    if (leaf.getIssuerX500Principal().equals(anchor.getSubjectX500Principal())) {
                        sameDn = true;
                        try {
                            leaf.verify(anchor.getPublicKey());
                            sigOk = true;
                        } catch (Exception ignored) {
                            // 同名但密钥不匹配：证书并非内置 CA 集合签发。
                        }
                    }
                }
                throw new CertificateException("chain fail: leaf=" + cnOf(leaf)
                        + " issuer=" + cnOf(leaf.getIssuerX500Principal())
                        + " anchors=" + anchorNames
                        + " sameDn=" + sameDn
                        + " sigOk=" + sigOk
                        + " len=" + chain.length
                        + " sans=" + sanSummary(leaf));
            }
            current = issuer;
        }
        throw new CertificateException("certificate chain too long");
    }

    private static void validatePinnedCa(X509Certificate ca) throws Exception {
        if (ca.getBasicConstraints() < 0) {
            throw new CertificateException("pinned certificate is not a CA");
        }
        ca.checkValidity();
        if (ca.getSubjectX500Principal().equals(ca.getIssuerX500Principal())) {
            ca.verify(ca.getPublicKey());
        }
    }

    private static boolean isPinnedAnchor(X509Certificate cert, List<X509Certificate> pinnedCas) {
        for (X509Certificate anchor : pinnedCas) {
            if (cert.equals(anchor)) return true;
        }
        return false;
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
        private final List<X509Certificate> pinnedCas;

        PinnedTrustManager(List<X509Certificate> pinnedCas) {
            this.pinnedCas = pinnedCas;
        }

        @Override
        public void checkClientTrusted(X509Certificate[] chain, String authType) throws CertificateException {
            throw new CertificateException("client certificates are not supported");
        }

        @Override
        public void checkServerTrusted(X509Certificate[] chain, String authType) throws CertificateException {
            verifyChain(chain, pinnedCas);
        }

        @Override
        public X509Certificate[] getAcceptedIssuers() {
            return pinnedCas.toArray(new X509Certificate[0]);
        }
    }
}