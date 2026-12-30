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
 * 2) 三个游戏提交接口的 multipart/form-data 请求体。
 * 不依赖 Android API，便于单独验证。
 */
final class StrategyUpload {
    static final int MAX_SOURCE_BYTES = 10_000_000;
    static final int MAX_ANTIBOT_ATTEMPTS = 5_000_000;
    static final String DEFAULT_TANK_TYPE = "cruiser";
    private static final String[] TANK_TYPES = {"cruiser", "scout", "sniper", "barrage", "heavy", "assault"};

    private StrategyUpload() { }

    static String normalizeGame(String game) {
        String g = game == null ? "" : game.trim().toLowerCase(Locale.ROOT);
        if ("mr".equals(g) || "microrts".equals(g)) return "microrts";
        if ("carbon".equals(g) || "tanks".equals(g)) return g;
        return null;
    }

    static String submitPath(String game) {
        String g = normalizeGame(game);
        if ("tanks".equals(g)) return "/api/tanks/submit";
        if ("microrts".equals(g)) return "/api/microrts/submit";
        if ("carbon".equals(g)) return "/api/submit";
        throw new IllegalArgumentException("unsupported game");
    }

    static String pagePath(String game) {
        String g = normalizeGame(game);
        if ("tanks".equals(g)) return "/tanks/";
        if ("microrts".equals(g)) return "/microrts/";
        if ("carbon".equals(g)) return "/carbon/";
        throw new IllegalArgumentException("unsupported game");
    }

    static String defaultPasteFilename(String game) {
        return "microrts".equals(normalizeGame(game)) ? "agent.py" : "submission.py";
    }

    static String normalizeTankType(String tankType) {
        String t = tankType == null ? "" : tankType.trim().toLowerCase(Locale.ROOT);
        if (t.length() == 0) return DEFAULT_TANK_TYPE;
        for (String id : TANK_TYPES) {
            if (id.equals(t)) return t;
        }
        return null;
    }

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

    static byte[] buildMultipart(String boundary, String game, String name, String description,
                                 boolean isPublic, String tankType, String token, String solution,
                                 String filename, byte[] fileBytes) throws IOException {
        if (boundary == null || boundary.length() == 0) throw new IllegalArgumentException("missing boundary");
        String normalizedGame = normalizeGame(game);
        if (normalizedGame == null) throw new IllegalArgumentException("unsupported game");
        String normalizedTankType = null;
        if ("tanks".equals(normalizedGame)) {
            normalizedTankType = normalizeTankType(tankType);
            if (normalizedTankType == null) throw new IllegalArgumentException("invalid tank type");
        }
        if (fileBytes == null) fileBytes = new byte[0];
        String safeName = (filename == null || filename.trim().length() == 0)
                ? defaultPasteFilename(normalizedGame) : safeFilename(filename);
        ByteArrayOutputStream out = new ByteArrayOutputStream(fileBytes.length + 1024);
        appendField(out, boundary, "name", name == null ? "" : name);
        appendField(out, boundary, "description", description == null ? "" : description);
        if (isPublic) {
            appendField(out, boundary, "is_public", "on");
        } else if ("microrts".equals(normalizedGame)) {
            // 官网 microRTS 表单未勾选公开时会显式提交 is_public=off
            appendField(out, boundary, "is_public", "off");
        }
        if ("tanks".equals(normalizedGame)) {
            appendField(out, boundary, "tank_type", normalizedTankType);
        }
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