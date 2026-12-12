import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import {
  opsLiveUrlFromPublicApiUrl,
  parseDotenvValue,
  resolveOpsLiveUrl,
  resolveVWorldApiKey
} from "@/lib/runtime-config";

const tempDirs: string[] = [];

afterEach(() => {
  for (const dir of tempDirs.splice(0)) {
    rmSync(dir, { force: true, recursive: true });
  }
});

describe("runtime config", () => {
  it("Python API VWorld 키가 UI 전용 키보다 우선한다", () => {
    expect(
      resolveVWorldApiKey({
        KTG_VWORLD_API_KEY: "python-key",
        NEXT_PUBLIC_VWORLD_API_KEY: "ui-key"
      })
    ).toBe("python-key");
  });

  it("Python API 키가 없으면 UI 전용 환경변수를 사용한다", () => {
    const root = mkdtempSync(join(tmpdir(), "kor-travel-geo-ui-runtime-"));
    tempDirs.push(root);

    expect(resolveVWorldApiKey({ NEXT_PUBLIC_VWORLD_API_KEY: "ui-key" }, root)).toBe(
      "ui-key"
    );
  });

  it("Python 프로젝트 루트 .env의 VWorld API 키를 읽는다", () => {
    const root = mkdtempSync(join(tmpdir(), "kor-travel-geo-ui-runtime-"));
    tempDirs.push(root);
    const uiDir = join(root, "kor-travel-geo-ui");
    mkdirSync(uiDir);
    writeFileSync(
      join(root, ".env"),
      [
        "# local secrets",
        "KTG_JUSO_API_KEY=unused",
        "KTG_VWORLD_API_KEY='python-dotenv-key'"
      ].join("\n")
    );

    expect(resolveVWorldApiKey({}, uiDir)).toBe("python-dotenv-key");
  });

  it("UI .env.local의 VWorld API 키를 읽는다", () => {
    const root = mkdtempSync(join(tmpdir(), "kor-travel-geo-ui-runtime-"));
    tempDirs.push(root);
    const uiDir = join(root, "kor-travel-geo-ui");
    mkdirSync(uiDir);
    writeFileSync(
      join(uiDir, ".env.local"),
      [
        "KTG_API_INTERNAL_URL=http://localhost:12501",
        "NEXT_PUBLIC_VWORLD_API_KEY=ui-dotenv-local-key"
      ].join("\n")
    );

    expect(resolveVWorldApiKey({}, uiDir)).toBe("ui-dotenv-local-key");
  });

  it("dotenv 값의 주석과 따옴표를 처리한다", () => {
    expect(parseDotenvValue('KTG_VWORLD_API_KEY="quoted-key"', "KTG_VWORLD_API_KEY")).toBe(
      "quoted-key"
    );
    expect(parseDotenvValue("# KTG_VWORLD_API_KEY=old", "KTG_VWORLD_API_KEY")).toBe("");
  });

  describe("resolveOpsLiveUrl", () => {
    it("https 공개 API URL을 wss 실시간 채널 URL로 바꾼다", () => {
      expect(resolveOpsLiveUrl({ KTG_PUBLIC_API_URL: "https://geo-api.example.com" })).toBe(
        "wss://geo-api.example.com/v1/ops/live"
      );
    });

    it("http는 ws로, 경로 접두는 유지한다", () => {
      expect(opsLiveUrlFromPublicApiUrl("http://127.0.0.1:12501/geo")).toBe(
        "ws://127.0.0.1:12501/geo/v1/ops/live"
      );
      expect(opsLiveUrlFromPublicApiUrl("https://geo-api.example.com/geo/")).toBe(
        "wss://geo-api.example.com/geo/v1/ops/live"
      );
    });

    it("자격 증명·query·다른 scheme·잘못된 값은 빈 값이다(polling으로 대체)", () => {
      expect(opsLiveUrlFromPublicApiUrl("https://user:pw@geo-api.example.com")).toBe("");
      expect(opsLiveUrlFromPublicApiUrl("https://geo-api.example.com/?x=1")).toBe("");
      expect(opsLiveUrlFromPublicApiUrl("ftp://geo-api.example.com")).toBe("");
      expect(opsLiveUrlFromPublicApiUrl("not a url")).toBe("");
    });

    it("내부 KTG_API_INTERNAL_URL은 브라우저 실시간 URL로 쓰지 않는다", () => {
      const root = mkdtempSync(join(tmpdir(), "kor-travel-geo-ui-runtime-"));
      tempDirs.push(root);
      const uiDir = join(root, "kor-travel-geo-ui");
      mkdirSync(uiDir);

      expect(resolveOpsLiveUrl({ KTG_API_INTERNAL_URL: "http://127.0.0.1:12501" }, uiDir)).toBe("");
    });

    it("루트 .env의 KTG_PUBLIC_API_URL을 읽는다", () => {
      const root = mkdtempSync(join(tmpdir(), "kor-travel-geo-ui-runtime-"));
      tempDirs.push(root);
      const uiDir = join(root, "kor-travel-geo-ui");
      mkdirSync(uiDir);
      writeFileSync(join(root, ".env"), "KTG_PUBLIC_API_URL=https://geo-api.example.com\n");

      expect(resolveOpsLiveUrl({}, uiDir)).toBe("wss://geo-api.example.com/v1/ops/live");
    });
  });
});
