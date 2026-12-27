# 电镀与阳极氧化电源官网（plating.nhpwr.com）

济南能华机电设备有限公司 · 电镀与阳极氧化电源产品站。纯静态站，零后端依赖，可直接部署到 GitHub Pages。

## 页面
首页 / 产品中心（5 个系列详情页）/ 应用行业（4 个）/ 技术方案（3 篇）/ 典型配置（4 条）/ 新闻资讯（5 篇）/ 关于我们 / 联系我们 / 404 / 英文首页，共 31 页。

## 部署（GitHub Pages）
```bash
git init && git add -A && git commit -m "init"
git remote add origin git@github.com:<账号>/zhengliu-nhpwr.git && git push -u origin main
```
仓库 Settings → Pages：分支 main / 根目录；Custom domain 填 `plating.nhpwr.com`，勾 Enforce HTTPS。

西部数码 DNS：主机记录 `plating`，类型 CNAME，值 `<账号>.github.io`。

## SEO / GEO 文件
sitemap.xml、robots.txt、llms.txt、ai-index.json、rss.xml，页内含 Organization / FAQ / Article / Breadcrumb JSON-LD。

## 联系方式
电话 0531-68684888 ｜ 手机/微信 18766446695 ｜ WhatsApp +8618766446695 ｜ 18766446695@163.com
济南市高新区联合财富广场 1 号楼 1506

## 再生成
内容与模板在项目 `build_extra/`（`pack_b.py` 为本站内容），运行 `cd build_extra && python3 build_all.py pack_b` 全量重建。
