package com.carbonleague.board;

import java.nio.charset.StandardCharsets;

/** 纯 Java 校验 StrategyUpload 的三游戏提交路径、字段与文件名规则。 */
public class StrategyUploadCheck {
    private static int checks = 0;
    private static int fails = 0;

    private static void check(boolean cond, String label) {
        checks++;
        if (cond) {
            System.out.println("  PASS " + label);
        } else {
            fails++;
            System.out.println("  FAIL " + label);
        }
    }

    private static String body(String game, boolean isPublic, String tankType,
                               String filename, byte[] fileBytes) throws Exception {
        byte[] payload = StrategyUpload.buildMultipart("BOUNDARY", game, "策略名", "说明",
                isPublic, tankType, "tok", "sol", filename, fileBytes);
        return new String(payload, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        check("microrts".equals(StrategyUpload.normalizeGame("mr"))
                && "microrts".equals(StrategyUpload.normalizeGame("MICRORTS"))
                && "tanks".equals(StrategyUpload.normalizeGame(" tanks "))
                && "carbon".equals(StrategyUpload.normalizeGame("carbon"))
                && StrategyUpload.normalizeGame("bad") == null,
                "game 规范化：mr/microrts/tanks/carbon，非法值返回 null");
        check("/api/submit".equals(StrategyUpload.submitPath("carbon"))
                && "/api/tanks/submit".equals(StrategyUpload.submitPath("tanks"))
                && "/api/microrts/submit".equals(StrategyUpload.submitPath("mr"))
                && "/carbon/".equals(StrategyUpload.pagePath("carbon"))
                && "/tanks/".equals(StrategyUpload.pagePath("tanks"))
                && "/microrts/".equals(StrategyUpload.pagePath("mr")),
                "三游戏提交接口与 Referer 路径正确");
        check("submission.py".equals(StrategyUpload.defaultPasteFilename("carbon"))
                && "submission.py".equals(StrategyUpload.defaultPasteFilename("tanks"))
                && "agent.py".equals(StrategyUpload.defaultPasteFilename("mr")),
                "粘贴提交文件名：捕碳/坦克 submission.py，microRTS agent.py");
        check("cruiser".equals(StrategyUpload.normalizeTankType(null))
                && "cruiser".equals(StrategyUpload.normalizeTankType("  "))
                && "heavy".equals(StrategyUpload.normalizeTankType(" Heavy "))
                && StrategyUpload.normalizeTankType("unknown") == null,
                "坦克型号规范化与非法值校验");

        byte[] source = "print(1)\n".getBytes(StandardCharsets.UTF_8);
        String carbonPrivate = body("carbon", false, "", "alpha.py", source);
        check(carbonPrivate.contains("name=\"name\"\r\n\r\n策略名")
                && carbonPrivate.contains("name=\"description\"\r\n\r\n说明")
                && carbonPrivate.contains("name=\"antibot_token\"\r\n\r\ntok")
                && carbonPrivate.contains("name=\"antibot_solution\"\r\n\r\nsol")
                && carbonPrivate.contains("name=\"contact_website\"\r\n\r\n\r\n")
                && carbonPrivate.contains("filename=\"alpha.py\"")
                && carbonPrivate.contains("print(1)\n")
                && !carbonPrivate.contains("name=\"is_public\"")
                && !carbonPrivate.contains("name=\"tank_type\""),
                "捕碳私有请求体字段与 filename 正确");
        String carbonPublic = body("carbon", true, "", "alpha.py", source);
        check(carbonPublic.contains("name=\"is_public\"\r\n\r\non")
                && !carbonPublic.contains("name=\"tank_type\""),
                "捕碳公开请求体含 is_public=on 且无 tank_type");

        String tanksPrivate = body("tanks", false, "heavy", "submission.py", source);
        check(tanksPrivate.contains("name=\"tank_type\"\r\n\r\nheavy")
                && !tanksPrivate.contains("name=\"is_public\"")
                && tanksPrivate.contains("filename=\"submission.py\""),
                "坦克私有请求体含 tank_type 且不提交 is_public");
        String tanksPublic = body("tanks", true, "scout", "submission.py", source);
        check(tanksPublic.contains("name=\"is_public\"\r\n\r\non")
                && tanksPublic.contains("name=\"tank_type\"\r\n\r\nscout"),
                "坦克公开请求体同时包含 is_public=on 与 tank_type=scout");

        String mrPrivate = body("mr", false, "", "agent.py", source);
        check(mrPrivate.contains("name=\"is_public\"\r\n\r\noff")
                && !mrPrivate.contains("name=\"tank_type\"")
                && mrPrivate.contains("filename=\"agent.py\""),
                "microRTS 私有请求体显式提交 is_public=off 与 agent.py");
        String mrPublic = body("microrts", true, "", "agent.py", source);
        check(mrPublic.contains("name=\"is_public\"\r\n\r\non")
                && !mrPublic.contains("name=\"tank_type\""),
                "microRTS 公开请求体含 is_public=on 且无 tank_type");
        String mrEmptyFilename = body("mr", false, "", "", source);
        check(mrEmptyFilename.contains("filename=\"agent.py\""),
                "microRTS 空文件名回退为 agent.py");

        boolean threwBadGame = false;
        try { body("chess", false, "", "submission.py", source); }
        catch (IllegalArgumentException e) { threwBadGame = true; }
        check(threwBadGame, "未知游戏被 Java 层拒绝");
        boolean threwBadTank = false;
        try { body("tanks", false, "unknown", "submission.py", source); }
        catch (IllegalArgumentException e) { threwBadTank = true; }
        check(threwBadTank, "非法坦克型号被 Java 层拒绝");

        System.out.println("\n检查项：" + checks + "，通过：" + (checks - fails) + "，失败：" + fails);
        if (fails > 0) System.exit(1);
    }
}
