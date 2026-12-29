package com.carbonleague.board;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Locale;

/**
 * 官网策略提交的纯 Java 辅助逻辑：
 * 1) /api/antibot/challenge 的 SHA-256 工作量证明；
 * 2) POST /api/submit 的 multipart/form-data 请求体。
 * 不依赖 Android API，便于单独验证。
 */
final class StrategyUpload {
    static final int MAX_SOURCE_BYTES = 10_000_000;
    static final int MAX_ANTIBOT_ATTEMPTS = 5_000_000;

    private StrategyUpload() { }

    /** 与官网前端 antibotSolve 同口径：SHA-256(token + ":" + attempt) 的十六进制以 difficulty 个 0 开头。 */
    static String solveAntibot(String token, int difficulty) throws Exception {
        if (token == null || token.length() == 0) throw new IllegalArgumentException("missing antibot token");
        if (difficulty < 0) difficulty = 0;
        if (difficulty > 12) throw new IllegalArgumentException("antibot difficulty too high");
        int fullBytes = difficulty / 2;
        boolean halfNibble = (difficulty % 2) == 1;
        byte[] prefix = (token + ":").getBytes(StandardCharsets.UTF_8);
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        for (int attempt = 0; attempt < MAX_ANTIBOT_ATTEMPTS; attempt++) {
            digest.reset();
            digest.update(prefix);
            digest.update(Integer.toString(attempt).getBytes(StandardCharsets.US_ASCII));
            byte[] out = digest.digest();
            boolean ok = true;
            for (int i = 0; i < fullBytes; i++) {
                if (out[i] != 0) { ok = false; break; }
            }
            if (ok && halfNibble && (out[fullBytes] & 0xF0) != 0) ok = false;
            if (ok) return Integer.toString(attempt);
        }
        throw new IllegalStateException("antibot solve failed");
    }

    static String safeFilename(String filename) {
        String name = filename == null ? "" : filename.trim();
        int slash = Math.max(name.lastIndexOf('/'), name.lastIndexOf('\\'));
        if (slash >= 0) name = name.substring(slash + 1);
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < name.length(); i++) {
            char c = name.charAt(i);
            if (c == '\r' || c == '\n' || c == '"' || c == 0) sb.append('_');
            else sb.append(c);
        }
        String out = sb.toString().trim();
        if (out.length() == 0) out = "submission.py";
        if (out.toLowerCase(Locale.ROOT).endsWith(".py")) {
            out = out.substring(0, out.length() - 3) + ".py";
        }
        return out;
    }

    static String newBoundary() {
        SecureRandom random = new SecureRandom();
        return "----CarbonBoard" + Long.toHexString(System.nanoTime())
                + Long.toHexString(random.nextLong() & Long.MAX_VALUE);
    }

    static byte[] buildMultipart(String boundary, String name, String description, boolean isPublic,
                                 String token, String solution, String filename, byte[] fileBytes) throws IOException {
        if (boundary == null || boundary.length() == 0) throw new IllegalArgumentException("missing boundary");
        if (fileBytes == null) fileBytes = new byte[0];
        String safeName = safeFilename(filename);
        ByteArrayOutputStream out = new ByteArrayOutputStream(fileBytes.length + 1024);
        appendField(out, boundary, "name", name == null ? "" : name);
        appendField(out, boundary, "description", description == null ? "" : description);
        if (isPublic) appendField(out, boundary, "is_public", "on");
        appendField(out, boundary, "antibot_token", token == null ? "" : token);
        appendField(out, boundary, "antibot_solution", solution == null ? "" : solution);
        // 官网同款蜜罐字段，正常提交保持为空
        appendField(out, boundary, "contact_website", "");

        write(out, "--" + boundary + "\r\n");
        write(out, "Content-Disposition: form-data; name=\"file\"; filename=\"" + safeName + "\"\r\n");
        write(out, "Content-Type: text/x-python; charset=utf-8\r\n\r\n");
        out.write(fileBytes);
        write(out, "\r\n--" + boundary + "--\r\n");
        return out.toByteArray();
    }

    private static void appendField(ByteArrayOutputStream out, String boundary, String key, String value) throws IOException {
        write(out, "--" + boundary + "\r\n");
        write(out, "Content-Disposition: form-data; name=\"" + key + "\"\r\n\r\n");
        write(out, value);
        write(out, "\r\n");
    }

    private static void write(ByteArrayOutputStream out, String text) throws IOException {
        out.write(text.getBytes(StandardCharsets.UTF_8));
    }
}