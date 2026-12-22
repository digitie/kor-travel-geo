const allowedDevOrigins = (process.env.KTG_UI_ALLOWED_DEV_ORIGINS ?? "")
  .split(",")
  .map((origin) => origin.trim())
  .filter(Boolean);

/** @type {import("next").NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // AGENTS.md는 저장소가 직접 관리한다. `next dev`가 규칙·업그레이드 블록을 써넣지 않게 한다.
  agentRules: false,
  // 웹 이미지에는 실행에 필요한 파일만 담는다(common container-base-images §6.4).
  output: "standalone",
  outputFileTracingRoot: import.meta.dirname,
  // next/image를 쓰지 않는다. 최적화 주소와 CPU별 sharp를 함께 뺀다.
  images: { unoptimized: true },
  outputFileTracingExcludes: { "*": ["node_modules/sharp/**/*", "node_modules/@img/**/*"] },
  // Manager의 ui-password 명령이 이미지 안에서 이 모듈을 불러온다.
  outputFileTracingIncludes: {
    "/*": ["package.json", "dist/admin-password.js", "dist/admin-password-rotation.js"].map(
      (file) => `node_modules/@kor-travel/ui/${file}`
    )
  },
  allowedDevOrigins,
  // CPU2·2GiB 빌드에서 host CPU 수로 worker가 과다 생성되는 것을 막는다.
  experimental: { cpus: 2, agentUpgrade: false },
  // GitHub 소스에서 빌드한 공개 배포물의 진입점을 그대로 사용한다.
  transpilePackages: ["vworld-map-core", "vworld-map-web"]
};

export default nextConfig;
