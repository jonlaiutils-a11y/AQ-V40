AQ V50.1 GitHub + Cloudflare Workers 部署研究版
建议新建 GitHub 仓库及独立 Worker，避免覆盖 V49.8。
iPad 文件 App 解压，将 worker.js、wrangler.toml、package.json、engine.js 和 public 目录上传到仓库根目录（public 内两个文件必须保持路径）。Cloudflare Workers 创建应用，连接 GitHub 仓库，选择分支，根目录留空，部署命令 npx wrangler deploy，Worker 名称与 wrangler.toml 一致（aq-v501-research）。无需本地命令行。若使用既有 Worker，需核对名称、构建设置及 ASSETS 静态资源绑定；本包不使用旧 D1。不要删除旧项目。
打开部署网址，点击开始全市场扫描，保持页面打开。名录及日K接口尚未联网验证，可能限流或失败。扫描覆盖率及失败数见页面。板块评分未实现，满分95；上升趋势不等于独立上升。仅沪深股票，不含ETF和北交所。无历史回测、后台扫描或实时性保证。研究评分不是概率。算法沿用 V50.0，非成熟实盘工具。
