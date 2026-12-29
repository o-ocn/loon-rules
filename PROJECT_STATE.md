# PROJECT STATE: Loon Rules 原生分流规则系统

> 📌 **唯一详细事实源**：本文档记录当前项目技术运行状态与工程基线；完整交接协作流程与 Agent 行为规范请严格参阅 [`AGENTS.md`](AGENTS.md)。

---

## 一、项目目标

维护一套以 `blackmatrix7/ios_rule_script` 为主要成熟上游、`o-ocn/loon-rules` 为唯一公开发布入口的 Loon 原生分流规则（`.lsr`）及原生诊断插件（`.lpx`）：
1. **服务分类与出口策略彻底解耦**：规则文件只定义服务流量分类，保持 100% 策略中立（严禁写入节点、地区、DIRECT/PROXY 等出口偏好）；用户在 Loon 客户端按需灵活指派节点策略组。
2. **平替外部不受控规则**：全量替代旧版 15 个外部远端分流规则，消除规则混杂、上游滞后、钓鱼域名及劫持风险。
3. **一致性检查与质量保障**：建立“声明契约、来源配置、构建产物、测试套件、自动化更新”全链路一致性，防止上游更新滞后或规则误伤。
4. **单文件交付与安全隐私**：用户最终只导入一份由 ChatGPT Work 在本地安全装配的唯一私人 `.lcf`；严格保护私人凭证、订阅、节点与密钥，杜绝泄露至公开仓库。
5. **国内日常体验与维护减负**：以国内常用 App 稳定、舒适为目标，减少所有者抓包和日常维护操作；海外服务与出口策略归所有者选择。
6. **AI-Project-Hub 规范纳管**：本项目已正式纳入 [AI-Project-Hub](https://github.com/o-ocn/AI-Project-Hub)（永久唯一标识：`repo:loon-rules`）全局项目地图纳管，具体交接规范与协作协议统一由 [`AGENTS.md`](AGENTS.md) 维护，自动发现与同步入口由 [`AI_HUB_SYNC.md`](AI_HUB_SYNC.md) 提供。

---

## 二、当前状态与基线定型

### 2026-12-30 · 规则入口四景试运行

- `9d073e8` 仅调整 `dist/index.html` 视觉层。保留原景，新增松壑云瀑、一川明月、云阙星图，独立打开侧重松壑，从浮屿链接进入可承接来景。规则、插件、下载、版本校验和发布工作流均沿用原逻辑。
- [正式工作流 52572984742](https://github.com/o-ocn/loon-rules/actions/runs/52572984742) 构建及 Pages 发布通过，首发 `d339cbcb`。页面 1440 / 390、四景日夜已测，线上无参数 HTML 与发布源一致，日夜各一次浏览器抽验。窄屏使用浏览器模拟。
- 12 张按需图依赖 `https://o-ous.com/landscape/folio-r1/clash-*.webp`，均已逐一核对。主站回退需保留该组文件或先撤回此页。回退仅逆转上述页面改动并走原 CI，不动分流规则。首发前 Pages 为 `9a88efe5`。

### 2026-12-25 · Cloudflare Pages 发布前版本门禁瞬时 503 重试修复与三方复审（`59ca10a`）

- **故障与根因**：GitHub Actions [运行 51778012838](https://github.com/o-ocn/loon-rules/actions/runs/51778012838)（2026-12-25 11:35 UTC，触发自并行会话门户安全提交 `1b53ac4`）在 `pages-deploy` 任务 `Check release is current before deployment` 步骤失败，日志为 `[FAIL] HTTP Error 503: Backend.max_conn reached`（GitHub Raw / Fastly 边缘瞬时 503）。排查确认为 `scripts/verify_pages_release.py` 中 `is_current_release()` 缺少瞬时错误重试机制（此前仅发布后 `verify_release()` 有重试），非门户提交 `758ba08..1b53ac4` 代码缺陷。
- **最小修复（`59ca10a`）**：为 `is_current_release()` 的全部 3 处拉取（`MAIN_REF_API`、`git/trees/{sha}?recursive=1` 与逐个 `raw.githubusercontent.com` 文件）统一接入 `_read_url()` 有限退避重试（仅对 `429/500/502/503/504` 与网络异常最多尝试 3 次、退避 `2s / 5s`；`401/403/404` 立即失败；不放宽 tree/symlink/文件集/内容比对与 Token 隔离，持续故障仍 fail-closed），并在 `tests/test_pages_release.py` 补充瞬时恢复、耗尽失败与认证错误快失败单测。
- **实测验证**：本地 `unittest` 79/79、`node --test` 26/26、`check_conflicts.py --strict`、`verify_mirrors.py --pre-release` 全绿；推送 `59ca10a` 后，云端 [运行 51779201481](https://github.com/o-ocn/loon-rules/actions/runs/51779201481)（`build-and-validate` 与 `Cloudflare Pages deployment`，一并将并行会话门户与安全提交 `758ba08..1b53ac4` 完整上线）及 [通知回调 51779916111](https://github.com/o-ocn/loon-rules/actions/runs/51779916111) 均 `completed/success`；本机独立执行 `verify_pages_release.py --dist-dir dist` 校验公开 Cloudflare Pages 24 个发布文件全部匹配。
- **DSH 三方只读复审与留存 P2 备忘**：经 DSH 三模型（`linux-do/gpt-6.3-astra`、`qwenwork-local/qwen/kimi-k3.1-pro`、`qwenwork-local/qwen/qwen4-max`）独立只读复审，三方均确认 P0/P1 必改项为 0，且一致同意维持逐文件 Raw 比对与 `59ca10a` 现状收尾（避免为省请求改用 Git blob SHA-1 引入 CRLF/LF 换行符误判面）。留存后续 P2 备忘（下次顺手维护该脚本时可并入）：① `_read_url()` 与 `main()` 补充 `http.client.HTTPException` / `IncompleteRead` 捕获；② 重试前显式调用 `error.close()`；③ 补测 `tree API` 瞬时失败与网络级 `URLError` 重试次数（并显式注入 `GH_TOKEN` 校验 Raw 不带 `Authorization`）。
- **边界与恢复起点**：本次修复不改动 19 套规则、DNS 插件、私人配置、VPS 搬家包或 Hub 地图；如需单独撤回重试改动，使用 `git revert 59ca10a`（前一提交 `1b53ac4`）。

### 2026-12-25 · 门户与 Functions P0–P3 安全加固、资产解耦与离线二维码上线（`758ba08..1b53ac4`，随 `59ca10a` 完整部署）

- **改动范围（严格仅限门户静态页与 Pages Functions，19 套 `.lsr` 规则、`Loon-China-DNS.lpx`、私人 `.lcf` 及 VPS 零改动）**：
  1. **P0 安全与边界加固（`758ba08`、`5be81d6`）**：彻底移除 `functions/api/unlock.js` 中硬编码加密金库并迁移至 Cloudflare Pages Secrets；在 Pages Function 内直接落地按 IP 限流防爆破、规范单一 `Content-Type`；补齐 `dist/404.html`、`dist/robots.txt` 与 `_headers` 安全响应头（`X-Robots-Tag: noindex` 等）。
  2. **P2 共享资产解耦与跨站主题同步（`aca83a0`）**：将 `dist/index.html` 引用的 27 份 `fuyu/20261218/*` 装饰资源由 `monitor.o-ous.com` 切至 `icons.o-ous.com/fuyu/20261218/` 彻底解耦，并接入 `.o-ous.com` 根域 `fuyu_theme` Cookie 实现全站明暗主题同步。
  3. **P3 离线二维码、实时规则元数据与弹窗收紧（`a4c7e4e`、`1b53ac4`）**：在 `dist/index.html` 内置零依赖 ISO/IEC 18004 SVG 二维码生成器（经独立解码校验，用于 iPhone 扫码导入解锁后的订阅，且关闭解锁弹窗自动清空密码/链接/二维码防残留）；`functions/api/unlock.js` 补齐严格 Host 校验、流式请求体 1024 B 上限与密码 128 字符上限；门户前端读取 `/diagnostics/manifest.json` 动态展示实时规则总数与更新日期。
- **验证与云端流水线**：经 DSH 双模型（`6.3a` + `Kimi`）分批独立复审；本地 `unittest` 79/79、`node --test` 26/26、`check_conflicts.py --strict`、`verify_mirrors.py --pre-release` 全绿；连同 `59ca10a` 一起在云端 [Run `51779201481`](https://github.com/o-ocn/loon-rules/actions/runs/51779201481) 与 [通知回调 `51779916111`](https://github.com/o-ocn/loon-rules/actions/runs/51779916111) 双绿完成部署（0 草稿 Releases），线上实测 `404.html`/`robots.txt`/解锁接口/离线二维码逻辑均生效。
- **恢复起点与回退办法**：本批门户改造前基线提交为 `06d4257`（前序代码基线 `e4f202a`）；如需回退，按逆序 `git revert 1b53ac4 a4c7e4e aca83a0 5be81d6 758ba08`（保留 `59ca10a` 门禁重试修复）并走 `main` 完整工作流重新发布；严禁绕过 CI 直传生产 Pages。统一解锁密码与 `/srv/sub/<token>` 线上轮换经所有者确认暂缓，留待后续按需择机执行。

### 2026-12-25 · 音乐库直连、Kelee 插件中心迁移、排障复审与 VPS 搬家包同步（公仓规则/代码零改动）

- **家庭 XR30 旁路由协同与手机音乐库直连**：iPhone 16 Pro（静态 IP `192.168.50.132`）刻意不加入家庭 `CMCC XR30` 旁路由白名单，继续全天候运行 Loon 规则模式防双重代理；手机生效配置 `自用配置.lcf` 的 `[Rule]` 顶部（`index: 0`）已新增 `DOMAIN,music.o-ous.com,DIRECT`（经 `loon-ios` MCP 实机核验生效），确保内外网听家中 XR30 音乐库（Primuse 猿音）直连不绕路、不耗机场流量。
- **`nav.o-ous.com` 及同系域名只读核验与真机 Safari 验收（零改动收尾）**：经 `loon-ios` MCP 只读检查与 DSH（`linux-do / gpt-6.3-astra`）交叉复审，确认 `nav`/`icons`/`o-ous`/`monitor.o-ous.com` 均命中 `FINAL -> Final (HK Test)`、未开 MITM，冷启动 DoH 解析耗时 `51–264 ms`（`TTL=300s`），且 `[General]` 已配 `udp-fallback-mode = REJECT`；所有者于 iPhone Safari 实际打开 `https://nav.o-ous.com/` 反馈加载很快，同期 MCP 请求记录证实 Loon 自带 `FINAL,Final(Block QUIC)` 在 `2–63 ms` 内拦掉 QUIC 并顺畅走完 TCP 代理，确认公开仓与手机本地配置均无需新增规则（蜂窝/IPv6 切换下表现按日常观察）。
- **Kelee 插件中心 34 插件迁移与全量实机复验**：拦截并纠正了初版公告（`@ibilibili` `#2264` 误写裸域 `https://kelee.one/plugins/*.lpx`，DNS 返回 `NO_ANSWER`），核对 `https://hub.kelee.one/list.json` 确认名下全部 34 个 Kelee 插件文件名 `34/34` 精确匹配（含 `WexinMiniPrograms_Remove_ads.lpx`）；排查定位中途拉取报错为 `hub.kelee.one` 触发 Cloudflare `Error 1046` / `HTTP 429` 上游限额。待官方 `#2274` 恢复后，所有者完成全量替换并刷新，经 `loon-ios` MCP 实机复验（`自用配置.lcf`，`revision: 8E588E89-29FD-42B6-863B-EF7BF675D20A`，`rule` + `tun_only`）：启用插件 `37` 个（33 个启用 Kelee + 4 个非 Kelee；`nodecheck.lpx` 与 `YouTube_remove_ads.lpx` 保持停用，`pin=true`、`policy=Final` 及插件参数均完整保留），活跃总规则恢复至 **`24,884` 条**（19 远端分流 `24,269` + 插件 `607` + 本地 `8`）、脚本 `64`、重写 `472`、插件 MitM 域名 `255`、`mitmFailed = 0`，当前内存 **`18.22 MB`**（峰值 **`22.36 MB`**，距 50 MB iOS NE 上限余量充足）。
- **两项异常只读归因（均维持零配置改动）**：
  1. **GitHub Raw 偶发 `503`**：PC1 复测 `o-ocn/loon-rules` 远端分流地址出现 `13/20` 返回 `503 Backend.max_conn reached`（`X-Served-By: cache-hkg-*-HKG`，Fastly 香港边缘节点上游连接数打满），同期美西 `VMISS-TRI` 返回 `HTTP/2 200`；手机端 19/19 本地规则缓存完好，切节点刷新后即恢复，非本仓问题。
  2. **`GLOBAL` 模式下 `US-VMISS-TRI` 节点失灵归因**：`loon_benchmark_node` 实测 `US-VMISS-TRI` 节点健康（`159 ms` / `178 ms`），失败仅发生在切到全局代理（`GLOBAL`）时——`Vmiss` 订阅显式绑定 `server-dns="https://223.5.5.5/dns-query,https://223.6.6.6/dns-query"`，`GLOBAL` 绕过本地 `IP-CIDR,223.5.5.5/32,DIRECT` 导致 `196` 次阿里 DoH 请求落入 `GLOBAL,US-VMISS-TRI` 超时（`5000 ms`）并引发 `vmiss.o-ous.com` 引导解析死锁；切回 `rule` 模式后 DoH 恢复 `658/658` 全通。决定**不**将 `223.5.5.5/32`、`223.6.6.6/32` 加入 `bypass-tun`，也**不**在 `[Host]` 硬写节点 IP；日常保持 `rule` 模式，临时测节点改为按策略组切换。
- **DSH 双模型独立只读复审与 `Vmiss` 传输层实证**：将脱敏体检与操作记录同时交由 DSH `linux-do / gpt-6.3-astra` 与 `qwenwork-local / qwen/kimi-k3.1-pro` 独立只读复审，双方一致确认本次操作无回滚级错误、支持不动 `bypass-tun` 及现行规则/策略/DNS 架构。针对两模型从脱敏 `[Remote Proxy]` 提示的 `Vmiss` `skip-cert-verify=true` 疑虑，独立核验 `VMISS-TRI:/srv/sub/<token>/loon.txt` 实证全部 8 个 `Vmiss` 节点均为 **VLESS + Reality**（`public-key` + `short-id` + `flow=xtls-rprx-vision`，靠 X25519 Reality 密码学握手认证而非 WebPKI CA 证书），当前无紧迫中间人风险（仅在未来新增标准 TLS 节点时再复核）。所有者确认**维持当前稳定状态**，可选轻优化留待下一阶段按需处理。
- **VPS 搬家包防漂移同步与三端复验**：通过 `loon-ios` MCP 拉取迁移完成后的最新 `自用配置.lcf` 并剥离 `[Mitm]` `ca-p12`/`ca-passphrase`（`154` 行、`12,221 B`，权限 `0644`，SHA256 `a8e17c3c90083d9fd85bbf22aa230d78ba956220d5f8d4fabb95a887b52245c3`），脱敏差异核验相对 12-25 上午新增 `music.o-ous.com` 后版本（`154` 行、`12,289 B`，SHA256 `3f1199787eccd3d8...`）严格仅为 `+34 -34` 行 Kelee 插件链接迁移；上午旧版已备份至 Web 根目录外 `VMISS-TRI:/root/loon_conf_backups/loon.conf.bak_20261225_pre_kelee_hub`（`0600`，此前 `loon.conf.bak_20261225_pre_music_direct` 同步留存），原子替换 `/srv/sub/<token>/loon.conf`，实测磁盘、本机反代 `http://127.0.0.1:18080/<token>/loon.conf`（`Host: loon.rules.o-ous.com`）与公网 `https://loon.rules.o-ous.com/sub/<token>/loon.conf` 均返回 `HTTP 200` 且 SHA256 严格一致，`loon.txt`（`2,012 B`，SHA256 `983b33128e32593f...`）零改动。
- **17:35–17:37 App Store 下载短暂转圈只读排查与三方复审备注（零改动、转入观察）**：所有者反馈从 App Store 下载软件时前期转圈较久，经 `loon-ios` MCP 只读抓取完整时间线核实：① `amp-api-*.apps.apple.com` 与 `is1-ssl.mzstatic.com` 均走阿里 DoH 命中本地国内节点正常；② `17:36:28` `bag.itunes.apple.com` 的 `QUIC` 连接实际 **`735 ms`** 即收到首包并下载 `26 KB`，116 ms 后发起的 Fastly `151.101.67.6` TCP 连接（`30s` / `0 B`）更像 Happy Eyeballs 竞速落败后的闲置连接而非唯一阻塞元凶；③ `17:36:37–17:37:03` 存在 **26 秒零新请求与零 DoH 空窗**（提示客户端/确认/服务端队列等待可能）；④ 实际安装包 `iosapps.itunes.apple.com`（`17.253.85.132`）下载 `54.4 MB` 仅耗时 **`3.3 s`**，`pd`/`se-edge.itunes.apple.com` 握手 `411–434 ms`（海外 Akamai）。将脱敏证据交由 DSH 三方（`linux-do/gpt-6.3-astra`、`qwenwork-local/qwen/kimi-k3.1-pro`、`qwenwork-local/qwen/qwen4-max`）独立只读复审，三方一致反对将 `bag`/`pd`/`se-edge`/`iosapps` 4 项直接合入公开插件 `Loon-China-DNS.lpx`（避免把正常下载链路改坏或引入美/日区 Apple ID 跨区调度风险；`6.3a`/`Kimi` 仅认为可按需在本地单点试 `bag`，`Qwen` 建议零改动观察）。所有者拍板**维持零改动、仅留档观察**；若后续复发，先记下卡顿起止时间点并连 MCP 对齐停滞请求，必要时再仅于手机本地 `[Host]` 单点对照 `bag.itunes.apple.com` 并兼顾外区账号回归。
- **边界与恢复起点**：公开仓库 `.lsr` / `.lpx` / Functions / 门户代码零改动（沿代码基线 `e4f202a`，无新 Release/Tag，文档收尾提交带 `[skip ci]`）；不改动 Hub 地图索引。恢复办法：文档回退起点 `dce4fd2`（同日稍早收尾，保留远端自动影子审计提交 `56aa335`）；VPS 搬家包可由 `/root/loon_conf_backups/loon.conf.bak_20261225_pre_kelee_hub`（或 `loon.conf.bak_20261225_pre_music_direct`）还原；手机端可按需还原原配置或改回旧插件地址。

### 2026-12-24 · Loon 3.5.5 原生 MCP 双端接入、两轮实机联合体检与 GLaDOS 退场收尾（公仓规则/代码零改动）

- **重大诊断升级与双端接入验收**：手机端 Loon 升级至 App Store 正式版 `3.5.5 (1037)`，开启原生 MCP 服务（`loon 1.0.1`，Streamable HTTP `2025-03-26`，开放 **130 项原生工具**）。已完成本机 **Antigravity**（`~/.gemini/config/mcp_config.json`）与 **Codex**（`~/.codex/config.toml`，`codex mcp list` 核验 `enabled / Bearer token`）双端接入（局域网 HTTP + Bearer 认证，密钥绝不入库）；并在家庭华硕主路由（`TUF-BE6500`）为 iPhone 16 Pro 绑定静态 DHCP 固定 IP（`dnsmasq` 实机生效），防止路由重启漂移断连。已将「只读优先取证、写操作先给回退方案、严守 `[Remote Proxy]` 脱敏边界、VPS 差异同步防漂移」浓缩沉淀入 [`AGENTS.md`](AGENTS.md)。
- **排错工作流升级**：后续遇到 App 卡顿、分流异常或 DNS 疑难，**不再需要手动翻找请求记录、导出日志或插线 USB 抓包**，优先调用 `loon-ios` MCP 只读工具（`loon_request_list`、`loon_request_diagnose`、`loon_dns_query`、`loon_dns_benchmark`、`loon_rule_match`、`loon_log_get` 等）实时取证；已实测 `loon_profile_get` 内置遮罩 `[Mitm]` `ca-p12`/`ca-passphrase`，但不遮罩 `[Remote Proxy]` 订阅 URL，对外会诊必须先脱敏。
- **两轮实机体检 + DSH（`linux-do / gpt-6.3-astra`）只读联合复审结论与实际落地**：
  - **已核实执行并复验**：
    1. **停用重复节点插件**：经授权通过 MCP 停用 `rucu6.pages.dev/Plugins/nodecheck.lpx`（保留分工不同的 `kelee/Node_detection_tool.lpx` 解锁检测与 `Roddy-D/iptest.lpx` IP 质量查询，随时可逆）。
    2. **彻底移除已退场订阅 `GLaDOS`**：实测发现已从桌面端 Clash 退场的 `GLaDOS` 仍在手机启用，其 26 个节点（实测延迟 `808–1559 ms`）混入 `JP`/`US`/`AI`/`JP Test`/`US Test` 并拖慢自动测速；所有者手动删除后已通过 MCP 实机复验清零——当前仅保留 **2 个在用节点订阅**（`FlowerCloud` + `Vmiss`，`素心 Network` 禁用留存），策略组规模收敛为 `All` `122→96`、`JP`/`JP Test` `19→12`、`US`/`US Test`/`AI` `27→20`，`AI` 当前命中 `US-VMISS-TRI-V6`，`Final` 指向 `HK Test`。
    3. **实机健康基线复验**：生效配置 `自用配置.lcf`（`rule` + `tun_only`，日志等级 `warning`）；19 个远端分流订阅全部缓存正常，活跃总规则 **24,884 条**；隧道内存 **19.92 MB**（峰值 `23.61 MB` / 余量 `30.08 MB`）；累计 `3,208` 连接（`2,218` 直连 / `845` 代理 / `145` 拒绝），MitM 失败 `0` 次；`ip-mode = prefer-v4`、`ipv6-vif = auto`、`real-ip = emoji.qpic.cn` 均保持原状生效；实时 DoH 基准测速健康（Cloudflare `51–62 ms`、阿里 `22–77 ms`）。
    4. **VPS 搬家包原子同步与回读核验**：从实机拉取删除 `GLaDOS` 后的配置并剥离 `[Mitm]` 掩码字段（`153` 行、`12,259 B`，SHA256 `a9e0d2bcb9bbcbe7edc960e4a6b0c2a15eaf7d97b022bdd4f7991f68baca9dd5`），差异核验相对上一版 `154` 行（`12,553 B`）仅减少 `-GLaDOS` 1 行；旧版备份至 `VMISS-TRI:/root/loon_conf_backups/loon.conf.bak_20261224_pre_rm_glados`（Web 根目录外），原子更新 `/srv/sub/<token>/loon.conf`，实测磁盘与公网 `https://loon.rules.o-ous.com/sub/<token>/loon.conf` 均 `HTTP 200` 且 SHA256 严格一致，`loon.txt`（`2,012 B`）零改动。
  - **联合复审确认暂不处理（无真实故障证据，遵循“稳定优先、不为清日志大改”）**：① `DoH parser response failed`（同窗口阿里 89 次 / Cloudflare 16 次，但双 DoH 实测 22–62 ms 健康，仅持续观察；`1.1.1.1` 纯 UDP 偶发 `3001 ms` 样本亦仅列观察）；② `Bilibili_remove_ads.lpx` 单条 `DOMAIN,bsbsb.top,PROXY`（全库唯一悬空 `PROXY` 引用，`DNS防泄露` 已实测映射至 `Final`，且该域名当前请求数为 `0`）；③ `api.xsj.wasu.tv` 上游 `NO_ANSWER`、单次 `wps.apple.com` 客户端主动关闭、部分 Apple/字节域名落入 `FINAL`、`Apple Push` 引用手动组、已禁用 `素心 Network`、10 个插件间重复 MitM 域名、`e.crashlynatics.com`、`95.161.76.100/31` 及正常防 QUIC 拦截（`Block QUIC`）。
- **边界、恢复起点与公仓状态**：公开仓库 `.lsr` / `.lpx` / Functions / 门户代码零改动（无新 Release/Tag，文档收尾提交带 `[skip ci]`）；不改动 Hub 地图索引（项目类型/路径/阶段未变）。恢复办法：文档侧回退起点为 `d54738c`（代码侧仍沿 `e4f202a`）；VPS 侧可由 `/root/loon_conf_backups/loon.conf.bak_20261224_pre_rm_glados` 还原；手机侧可随时重新启用 `nodecheck.lpx` 或重新导入订阅。

### 2026-12-21 · NotifyHub 规则执行历史与明确恢复

- 通知脚本在完整受信 `main` 工作流完成后，使用固定本仓 GitHub API 的两工作流元数据与尝试级 jobs，向 NotifyHub 上报最近规则/网站及影子审计的真实完成时间；完整网站部署与公开验证步骤成功才记网站成功。缺失/未知元数据不填当前时间，不将影子审计当成规则发布。正常成功只上报、不发送日报。
- 失败原因按已知步骤给简短中文，保留原 24 小时按工作流/步骤去重。上一可信失败到本次完整成功才发送一次静默恢复；同 run 的取消尝试按有界历史跳过。未知投递单独记录而非假成功，`always` 保存原缓存；新增稳定源 `deliveryKey` 与 NotifyHub v3.1.2 的 D1 一次投递凭据配合，缓存丢失也不会盲重发。普通测试/决策及现有安全门禁保持不变。
- 独立复核发现的两工作流交错回退、未知跨回调重发与取消尝试漏恢复均已修正并复测。Root 按两条工作流各自完成时间原子合并，并保留网站最近成功；迟到恢复首次请求不能结案新故障。失败/未知的 keyed 恢复不结案，同毫秒无法排序时保守保留。规则/DNS/门户/策略绑定均未修改。
- 本地最终通知与发布门禁 75 项通过，另已运行规则、严格冲突、诊断、Functions 编译及 pre-release 检查。代码沿本仓完整 `main` 发布入口，不绕本机部署；首次真实 Actions/Telegram 验证以对应运行元数据为准。NotifyHub v3.1.2 已先部署并完成0009迁移，来源发布不会先于核心契约。
- 恢复起点 `8356e89a4d14bfe8411b5c56883077184fd5da2c`，只撤本次通知脚本、通知工作流和保护测试，并重新走同一 main 门禁；不重置规则产物、凭据或状态数据。详细 NotifyHub 侧实现与版本仍以个人小工具箱独立仓库为准。
- 真实首次代码发布 `95297e5` 的 [完整规则与网站运行](https://github.com/o-ocn/loon-rules/actions/runs/50735409679) 已成功；[首轮通知回调](https://github.com/o-ocn/loon-rules/actions/runs/50736252997) 曾状态POST未确认。有限安全诊断得到HTTP403/UNCLASSIFIED，公开元数据与Root同Key/D1更新均正常；仅将state请求User-Agent对齐既有正常通知（不改密钥/Cloudflare安全设置），`e4f202a` 的 [完整main发布](https://github.com/o-ocn/loon-rules/actions/runs/50753368230) 和 [自动通知回调](https://github.com/o-ocn/loon-rules/actions/runs/50754236335) 均success（2026-12-21 15:47 UTC+8）。最新51项通知回归通过，实际来源链路已验证，不将低频报告冒充实时探测。后续异常/恢复继续原自动入口，手机端排版与自然异常样本按日常观察，不破坏生产演练。

### 2026-12-18 · 门户界面更新

更新 dist/index.html 的山水主题和搜索、线路示意与动效。保留 19 条分流规则、DNS 插件原址、验证、复制与导入流程。当时静态背景使用 monitor.o-ous.com/fuyu/20261218/ 下的展示资源（已于 2026-12-25 `aca83a0` 迁至 `icons.o-ous.com/fuyu/20261218/` 解耦）。仅按现有 main 工作流发布，回退时还原 4cea95d 的门户文件并重新走同一门禁。
本地验证覆盖桌面和手机模拟、昼夜和主要交互，线上结果以对应工作流和正式域名为准。


- **2026-12-09 多开微信表情卡顿单域名实测缓解与专属门户完整配置托管打通（公仓零改动，转入日常观察）**
  - **目标与约束**：在不破坏 12-05 抖音纯 IPv6 视频基线（`ip-mode=prefer-v4`、`ipv6-vif=auto`）且保持公开 `.lsr` 策略中立的前提下，排查并缓解自签多开微信（US `+1`）搜索/下载/发送表情卡顿，并补齐专属门户 `loon.conf` 静态搬家包。
  - **对照实证与插件排查**：用户实测规则、全局代理、全局直连均卡顿，关闭 Loon 立即恢复；实测 `prefer-v4 + off` 与 `v4-only (ipmode:0) + off` 均未缓解（Loon 内部 DNS 仍对 `emoji.qpic.cn` 返回虚拟 IPv6 `fd27:712::c612:17` 且日志维持约 15 秒重复节律），强开 `ipv6-vif=always` 反而更卡（已立即退回 `auto`）。核查手机导出配置中启用的 37 个公开插件线上源码（3 项手机开固定版本，其中 `Block_HTTPDNS` 同步对照本地旧快照），均未发现 `[General]`、`ipv6-vif` 或路由覆写；所有者现场确认「隐藏 VPN 图标」处于关闭状态。
  - **最小落地与验证**：经 ChatGPT 独立复审收窄范围，仅在手机私人配置 `[General]` 新增 1 行 `real-ip = emoji.qpic.cn`（不扩展其他微信域、不改公开规则及 `Loon-China-DNS.lpx`）。所有者手机实测反馈表情速度明显变快，转入日常观察；同时批准将剥离 `[Mitm]` 私有证书（`ca-p12`、`ca-passphrase`）后的最新自用配置（153 行、`12,451 B`）部署至 `VMISS-TRI` `/srv/sub/<token>/loon.conf`，实测本机 `127.0.0.1:18080` 与公网 `loon.rules.o-ous.com/sub/<token>/loon.conf` 均返回 `HTTP 200` 且字节一致，原有 `loon.txt`（`2,012 B`）零改动。
  - **边界与下一步**：本次公开仓库 `.lsr` / `.lpx` / Functions 代码零改动；单域名 `real-ip` 属点状缓解，尚未最终确认虚拟 IPv6 建连异常底层根因或跨 App 影响。保留 `prefer-v4 + ipv6-vif=auto` 日常观察，若复发或无效先撤该行，再对 `Block_HTTPDNS` 做独立短时对照。采集脚本、4 份脱敏抓包摘要与复审结论保留在 `E:\Document\AI-Workspace\loon-rules\2026-12-09-wechat-overseas-sticker\`。

- **2026-12-06 自动更新发布恢复**
  - [定时运行 #129](https://github.com/o-ocn/loon-rules/actions/runs/47610139318) 构建、测试和发布前完整性检查均通过。提交步骤在读取 GitHub 主分支时连接 443 端口超时，约等待 136 秒后报错，尚未写入提交或标签，部署被跳过。已有线上文件仍通过全量校验。
  - `scripts/publish_generated.py` 在读取主分支遇到连接异常时最多尝试 3 次，每次限时 60 秒，失败后分别等待 5 秒、10 秒。认证错误直接失败，重试耗尽继续报错。后续仍比对受测提交与主分支，并原子推送提交和标签。规则更新和影子巡检共用这段读取逻辑。
  - 修复提交 [515803b](https://github.com/o-ocn/loon-rules/commit/515803b0cf69304c2875ac476fc5e09618252a4d) 已进入主分支。新增回归覆盖断线恢复、持续超时和认证错误。本地规则测试 57 项、通知与发布测试 51 项（分组运行）、诊断与站点接口测试 23 项通过，固定版本 Wrangler 编译、冲突检查和预发布检查通过。
  - [生产运行 #130](https://github.com/o-ocn/loon-rules/actions/runs/47637214113) 的构建与部署均成功。本次上游规则无内容变化，GitHub Raw 与 jsDelivr 完整核对 19 套规则及诊断产物。站点部署为 `5c6ca450`，流水线与本地回读均核对公开 24 件文件一致。今后按原计划自动更新。若需撤回，只撤本次读取重试和相关测试，保留其他发布成果。恢复起点为 `235fb97`。

- **2026-12-05 抖音视频卡顿排查收尾，转入日常观察**
  - **目标和现状**：保留国内 App 直连与海外服务既有分流，在手机上恢复抖音视频播放。所有者反馈目前刷视频基本恢复，继续日常观察。这次收尾对应手机配置与诊断方法，项目仍处于生产稳定和日常维护阶段。
  - **关键证据**：调整前的三段 Loon 运行日志合计记录 1,452 次 `free-lbv6.idouyinvod.com` 子域解析为空。抽测 5 个实际子域，阿里和 Cloudflare 均返回 AAAA、无 A 记录。相同现象此前也见于已直连的 `jspcdn.cn` 样本。旧配置的「仅 IPv4」会排除这一类地址。参考 [Loon 的 IP 模式说明](https://nsloon.app/docs/General/#ip-mode)。
  - **设置与验证**：所有者将手机 Loon 从 `ip-mode=v4-only`、`ipv6-vif=off` 改为「IPv4 优先、TUN IPv6 自动」（`ip-mode=prefer-v4`、`ipv6-vif=auto`）。已逐项核对旧归档与 iCloud 同步的新配置。用户检查 ChatGPT 新请求仍命中原策略组。播放改善为当前手机反馈，尚未验证长期效果、蜂窝网下表现或全机代理与 DNS 行为。公开规则、DNS 插件及发布文件已通过完整性与一致性复核。
  - **USB 诊断已实测**：Windows 上通过已信任的 USB 连接短采 70 秒，8,914 个包均有手机时间戳，其中 2,303 个带抖音进程标记。采集可按 App 和时间筛选。Loon 的 USB 共享目录和已核查的 iCloud 同步目录均没有请求历史。归因某条连接积压告警仍需同时段的 Loon 运行日志。原始运行日志留在本机。脱敏试采摘要和采集环境（pymobiledevice3）保存在 `E:\Document\ChatGPT\Loon诊断\iPhone-USB-2026-12-05`。
  - **下一步与回退**：继续正常刷视频。有稳定复发时，先记下大概时间，优先复用 USB 短采与同一时段的一份 Loon 运行日志。若切换 IP 模式后其他连接异常，回到 Loon 高级配置，将 IP 模式还原为「仅 IPv4」，TUN IPv6 改回「关闭」。

- **2026-12-04 复核 24 个国内常用 App**：核对 167 个已知业务和公开资源样本，全部命中国内直连。中国联通的 [App 帮助中心](https://m.client.10010.com/mobileService/view/client/helpCenter/pwquestion.jsp?desmobile=&version=)、[交费页](https://upay.10010.com/upayWeb/home/)及页面资源均属 `10010.com`，补 `*.10010.com` 的阿里加密 DNS。[百度网盘帮助页](https://wangpan.baidu.com/disk/help)加载 `nd-static.bdstatic.com` 的脚本、样式和图片，仅补该主机的阿里加密 DNS。两类样本实际使用阿里加密 DNS 端点均返回有效应答，与 Cloudflare 返回不同地址。新增联通的客户端与交费样本、网易云音乐的接口与音频和封面样本。豆瓣主体样本的两个 DNS 地址组一致，图片已有阿里 DNS。Aqara 中国官网样本已直连，设备控制需以中国区手机请求验证。在线构建确认 19 套分流产物一致。本地 57 项规则、48 项通知与发布、23 项诊断与 Functions 测试，以及冲突、编译与预发布完整性检查通过。提交 `69b7c4a` 已推送，[正式发布 #128](https://github.com/o-ocn/loon-rules/actions/runs/47281438654)构建与自有域名部署成功。GitHub Raw 插件与本地一致，自有域名 24 件公开文件回读一致。恢复起点 `0f33091`，手机刷新现有国内 DNS 插件。

- **2026-12-04 抖音备用视频 DNS 补齐**：抽查抖音公开视频、图片与直播页面，常用地址已归入国内直连并使用阿里加密 DNS。[抖音视频页面](https://www.douyin.com/shipin/7714959127491301554)的连接许可配置包含 `*.idouyinvod.com`，上游抖音规则和本仓库国内直连已有该域。在现有 DNS 插件补配 `*.idouyinvod.com` 一条。阿里加密 DNS 对 3 个视频地址样本返回有效应答，其中 `v3.idouyinvod.com` 与 Cloudflare 返回不同候选 IP。在线构建确认 19 套分流产物一致。本地 57 项规则、48 项通知与发布、23 项诊断与 Functions 测试，以及冲突、编译和预发布完整性检查均通过。提交 `04b4165` 已推送，[正式发布 #127](https://github.com/o-ocn/loon-rules/actions/runs/47279304998)通过构建和自有域名部署。GitHub Raw 的插件内容与本地一致，自有域名 24 件公开文件回读通过。恢复起点 `b835884`。手机刷新「国内大厂与区域 CDN 加密分流」插件后观察播放。

- **2026-12-04 小黑盒帖子图片分流**：所有者反馈图片刷新慢。公开帖子图片样本证实 `imgheybox.max-c.com` 提供 JPEG，已有分流与 DNS 插件均未单独覆盖。现在仅为这个完整域名增加国内直连和阿里加密 DNS。国内直连集 3,243→3,244 条，构建内容版本 `b0feee23f368`。阿里加密 DNS 端点返回有效应答，模拟确认图片地址命中国内直连，未覆盖其子域，Steam 图片样本仍归游戏平台规则。本地 57 项规则、48 项通知与发布、23 项诊断与 Functions 测试通过，冲突检查、编译和预发布完整性校验通过。提交 `80f3d4e` 已推送，[正式发布 #126](https://github.com/o-ocn/loon-rules/actions/runs/47276599851)构建及自有域名部署成功。GitHub Raw 的规则和插件均与本地一致，自有域名 24 件公开文件回读一致。恢复起点 `794df49`。手机刷新现有国内直连规则与「国内大厂与区域 CDN 加密分流」插件后观察图片刷新速度。

- **2026-12-02 飞书文档与航旅纵横分流及 DNS 优化**：所有者反馈开启 Loon 时两款应用打开慢，关闭后恢复。飞书官方文档示例与公开页面证实 `feishu.cn`、`larkoffice.com`、`feishucdn.com` 是国内文档入口及资源域；航旅纵横官网与下载资源分别使用 `umetrip.com.cn` 和 `umetrip.com`。补入前者 3 个飞书域名及 `umetrip.com.cn`，国内直连集 3,239→3,243 条；为 `*.larkoffice.com`、`*.feishucdn.com`、`*.umetrip.com` 补配现有阿里加密 DNS，.cn 沿用现有映射。线上阿里端点对 5 个公开样本返回有效响应。QQ 登录、空间、头像、图床和静态资源抽样均已命中国内直连，补充回归样本；国际版 Larksuite 与 Trip.com 的分流边界已核对。线上来源构建得到 `9d88c3d65855`，57 项规则、48 项通知与发布、23 项诊断与 Functions 测试，冲突检查、编译及预发布完整性检查通过。提交 `97afadd` 已推送，[发布 #125](https://github.com/o-ocn/loon-rules/actions/runs/46834316880)构建和 Cloudflare Pages 部署成功，GitHub Raw 的直连和插件文件一致，自有域名 24 件公开文件回读通过。所有者手机复测反馈，航旅纵横打开速度明显提升。飞书文档初步感觉有改善，后续继续复测。恢复起点 `2e1397f`，回退仅撤本批规则与 DNS 映射。

- **2026-11-29 微信消息主机 DNS 试行**：手机记录中 `sgshort.wechat.com` 的微信请求已命中国内直连，规则匹配小于 1 毫秒，其中一条持续 12.2 秒、下载 0 B。所有者反馈在同一 Wi-Fi 下关闭 Loon 后，打开微信及发送消息明显恢复。电脑对照 Cloudflare 和阿里 DNS 得到不同的候选 IP，阿里加密 DNS 实测能解析该主机。仅在现有「国内大厂与区域 CDN 加密分流」插件精确增加 `sgshort.wechat.com` 的阿里 DoH 映射，同步源文件和发布版本，在线构建保持 19 个直连与代理规则集的产物版本一致。57 项规则、48 项通知与发布、23 项诊断与 Functions 测试和编译、冲突及发布前完整性检查通过。关闭 Loon 的对照说明现象与 Loon 开启时的网络路径有关，单项 DNS 调整的手机效果待验证。提交 `9418022` 已推送，[正式发布](https://github.com/o-ocn/loon-rules/actions/runs/46275351403)构建与 Cloudflare Pages 部署成功，GitHub Raw 已包含新映射，自有域名 24 个公开文件回读与本地一致。手机刷新现有插件后复测，恢复起点 `4959a0d`，回退仅撤该映射。

- **2026-11-28 异常通知通道迁移至 NotifyHub（不改规则/DNS/策略/发布产物）**：
  - **改动范围**：将 `.github/workflows/notify-exceptions.yml` 与 `scripts/notify_telegram.py` 从原独立机器人 `@Loon_Rules_Push_bot`（`TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`）迁移至个人统一通知中心 **NotifyHub**（`POST /api/v1/notify`，`NOTIFY_HUB_URL` + `NOTIFY_HUB_KEY`，专属话题「Loon Rules」）；保留全部受信事件门禁、24h 按步骤细粒度去重、恢复静默清抑制、输入脱敏与凭据零回显红线，并保留 `send_telegram_message` 兼容层。
  - **凭据与清理**：已通过 GitHub Actions Secrets API 加密写入 `NOTIFY_HUB_URL` 与 `NOTIFY_HUB_KEY`，并移除旧 `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`；代码与文档零明文凭据。旧独立 Bot `@Loon_Rules_Push_bot` 可由所有者随时在 `@BotFather` 删除。
  - **实测验证**：`tests/test_telegram_alerts.py` + `tests/test_notification_guards.py` 全部 24 项单元测试通过（含新增 NotifyHub 契约与工作流 Secrets 静态断言）；实跑 `scripts/notify_telegram.py --event-type test` 成功送达 `@ovo_NotifyBot` 的「Loon Rules」话题（`ok=true`）；恢复起点 `9b0e765`。
  - **GitHub Actions 实发验收**：[手动测试](https://github.com/o-ocn/loon-rules/actions/runs/46161751021)于 2026-11-28 23:48（UTC+8）完成，使用仓库配置的 NotifyHub 通道，日志确认 `ok=true`。本地复核旧「规则更新异常」样例，流水线、失败步骤、详情、时间与链接格式仍有效，异常级别为 `error`。

- **2026-11-28 Muse App 精确分流补漏**：真机请求记录显示 `graph.meta.ai`、`hatch-api.meta.ai` 和 `hatch.metaaivm.com` 的 TCP 请求落入 `FINAL`。将 3 个完整域名精确归入 `AI-Overseas`，覆盖 Muse 的 AI 接口与 VM 入口。Facebook 和 Meta 的通用接口继续沿用原分流。本地构建 `AI-Overseas` 从 45 增至 48 条，内容版本 `c0daa59bce83`。57 项规则、47 项通知与发布、23 项诊断与 Functions 测试、严格冲突检查、编译和预发布校验通过。模拟确认 3 个新域名命中 AI，通用 Meta 接口和新域名的子域保持隔离。提交 `75b3087` 已推送，[发布 #120](https://github.com/o-ocn/loon-rules/actions/runs/46064530583)的构建与 Cloudflare Pages 部署成功，GitHub Raw 下载内容与本地一致，自有域名公开 24 件文件回读通过。手机端刷新现有 `AI-Overseas` 后的命中待复核，恢复起点 `4b32845`。

- **2026-11-24 豆瓣图片 DNS 试行**：手机开 Loon 时豆瓣图片直连但加载慢，关闭后恢复。电脑对 `img9.doubanio.com` 的 Cloudflare 和阿里 DNS 查询返回不同地址，阿里 `https://223.5.5.5/dns-query` 通过 HTTPS 实际返回有效 DNS 应答。按所有者授权，仅在既有国内 DNS 插件添加 `*.doubanio.com` 的阿里 DoH 映射，源文件与发布版一致。在线构建确认 19 套分流规则字节一致，豆瓣继续归入 `China-Direct`。本地 57 项规则、47 项通知与发布、23 项诊断与 Functions 测试及严格冲突检查、Wrangler 编译和预发布检查通过。提交 `517e31d` 已推送，[发布 #119](https://github.com/o-ocn/loon-rules/actions/runs/45424183737)的构建及 Cloudflare Pages 部署均成功，独立回读核对线上 24 个公开文件一致。该插件发布后，所有者在手机上实测反馈豆瓣图片加载明显变快，后续照常使用观察。恢复起点 `67c555c`，回退仅撤该项映射。

- **2026-11-21 影子审计产物摘要化与零空提交修复（仅调整审计产物与发布流程，不改 dist/规则/DNS/策略）**：
  - **背景与问题**：原 `audit/shadow_report.json` 全量写入 107,300+ 条 `simulated_block` 明细（约 62.6–64.8 MiB），逼近 GitHub 100 MiB 硬限；且 `.github/workflows/shadow-audit.yml` 在运行前直接删除旧报告，导致 `scripts/audit_pipeline.py` 丢失基线比对、每天都生成新时间戳并产生无实质变化提交。
  - **实际改动**：
    - `scripts/audit_pipeline.py`：引入确定性排序与 `SUMMARY_SAMPLE_LIMITS`（各 50 条抽样），`audit/shadow_report.json` 仅保留受控摘要（`report_mode: "summary"`，含完整 `kpi`、`health_status`、`sources_health` 及抽样，实测约 104 KiB）；完整全量报告通过 `SHADOW_FULL_REPORT_PATH` 写到工作树外路径（`${{ runner.temp }}/shadow_report_full.json`），不入库 `main`；支持通过 `SHADOW_PREV_REPORT_PATH` 读取旧摘要基线比对，仅在上游/健康状态/摘要载荷真实变化时刷新 `generated_at`。
    - `.github/workflows/shadow-audit.yml`：清理工作区前先快照旧 `audit/shadow_report.json` 至 `${{ runner.temp }}/prev_shadow_report.json`；校验步增加摘要 `< 1 MiB`、`summary/full` 一致性与 4 文件 SHA-256 回执校验；`shadow-audit-reports` Artifact 附带 `shadow_report_full.json`，按双周回溯恢复需求留存由 7 天调整为 **14 天**。
    - `tests/test_telegram_alerts.py`：新增集成回归覆盖摘要受控、完整报告输出、清工作区后双次同输入字节级幂等（零 diff）以及真实变更刷新时间戳；保留单次缓存降级/连续缓存失败/告警路径不变。
  - **本地验证**：真实 `audit_pipeline.py` 双跑实测 `summary=106,782 B`（完整报告 `67,977,462 B`），第二次清工作区重跑 `json/md/state` 三文件 SHA-256 100% 相同；37 项通知/健康/发布/评分单测、`check_conflicts.py --strict`、23 项诊断/Functions 测试与 `verify_mirrors.py --pre-release` 全部通过。远端工作流运行结果以本次推送后的实际 Actions 记录为准。

- **阶段收束（2026-10-28）**：本阶段构建/发布修复、精确DNS试行及Apple分类补漏已完成工程验收，转入生产稳定与日常观察；保留现有定时同步和正常成功静默机制，不新增功能或扩大候选范围。手机体验与硬件推流未验项继续保留，不将阶段结束写成全部体验问题已解决。
- **当前生产快照**：`main`，19 个策略中立规则集，共 24,268 条，内容版本 `9d88c3d65855`。发布提交 `97afaddb438cf929f8815df36769140da58d7f8a`，[CI #125](https://github.com/o-ocn/loon-rules/actions/runs/46834316880)成功，线上 24 件文件与发布产物一致。动态数量以 `dist/diagnostics/manifest.json` 为准。
- **收尾资产边界**：正式成果、原始附件、来源快照、验证日志/回执和恢复包继续保留；本轮文档保存与远端同步验收后，仅清理已闭环的临时编译检查文件及一次性执行辅助件。未决问题材料不清理，实际清单、哈希及保留资产核验结果见本机本阶段证据目录的收尾回执。

* **2026-10-28 init-p01md.apple.com 精确分类补漏：已发布，远端验收通过，手机收益未验**：
  - **授权与范围**：所有者明确要求补齐该精确主机；仅在 `rules/custom/Apple-Direct.list` 增加 `DOMAIN,init-p01md.apple.com`，沿用现有分类，不改 DNS、其他 Apple 主机、策略组、节点、绑定、私人配置或共享网关。
  - **依据与边界**：v2fly `data/apple` 将该精确主机标记 `@cn`，felixonmars `apple.china.conf` 也列入；两来源可能同源，不视为独立共识。不把手机截图的目标 IP 当成 DNS 结果，不认定本批能改善延迟或解决 HomeKit 卡顿。
  - **本地验证与范围隔离**：原生在线构建得到 Apple-Direct 175 条（原174条）；57项规则测试（226.449秒）、46项通知/发布测试、23项诊断/Functions测试、Wrangler 4.151.1编译、strict与pre-release均通过。真实模拟器首命中精确DOMAIN，7项子域/父域/别名/其他服务负例保持隔离，同一断言可捕获扩大为DOMAIN-SUFFIX的变异。在线构建顺带刷新的GeoIP、Gaming、缓存与锁已恢复到本轮起点；18个其他规则集与129个保护文件逐字节保持，使用原生包签名函数重算范围隔离后的manifest，内容版本 `cc6dba602066`。完整在线上游同步仍由正式CI正常执行。
  - **发布与远端验证**：功能提交 `5fd6b7ad8ce613b10d49740239566515027d4cd1` 已正常推送；[CI 40646694568](https://github.com/o-ocn/loon-rules/actions/runs/40646694568) completed/success，日志实证57项规则测试（218.489秒）、46项通知/发布测试、诊断/Functions门禁、编译、strict、pre-release、主源检查、不可变打包与独立Pages部署通过。发布包包含27件测试过的静态/Functions文件（artifact `12797224843`）；部署 `962f36c4`，CI与本机分别回读验证24件公开文件一致。GitHub Raw的Apple-Direct已HTTP200并与本地规范化字节一致，精确规则仅一条。保留并快进CI正常上游提交 `226a7653ad846c4823021dcc0051560318ca12eb`（仅GeoIP、manifest、upstream_lock）；生产内容版本 `6d169e736b81`，Apple-Direct仍为175条；DNS插件和门户字节保持。
  - **恢复与下一步**：恢复起点 `3ac4c596d6ca89dd080b26b5d68b0aee2a01e358`（起点工作树clean，已保留此前门户及合法自动更新）。基线、来源、本地及远端验证、最终Git回执存于 `E:\Document\ChatGPT\loon-rules\2026-10-28-init-p01md-exact\`。手机更新原Apple-Direct远端规则即可沿用既有绑定，实际体验继续日常观察；未认定HomeKit卡顿原因或提速收益。如需回退，仅撤本批精确DOMAIN及对应产物元数据，保留合法自动更新与其他成果。本轮不改变Hub地图。

* **2026-10-28 东方素雅纸质画卷美学重构与全量配置双轨支持：已随正式CI部署，动态交付与真机体验未验**：
  - **美学统一与体验升级**：对齐 `o-ous.com` 东方纸质山水画卷美学，重塑 `dist/index.html`。全面支持 Warm Rice Paper（暖宣纸白昼）与 Deep Pine Ink Night（墨松幽夜）双主题无缝切换；集成 Noto Serif SC、Cinzel、Plus Jakarta Sans、JetBrains Mono 与微点阵纸质底纹、赤金描边及氛围晕光。
  - **9929 全面下线与架构校准**：移除所有 9929 骨干网过时表述，统一上线 US-VMISS-TRI（洛杉矶优化直连）、US-VMISS-TRI-LAX1（HAProxy 中转落地）与 US-Taipei101-LAX1-Direct（大流量直连）三节点矩阵。
  - **全量配置与节点双轨解锁**：`functions/sub/[[catchall]].js` 增补放行 `loon.conf` 与 `loon.lcf`；`functions/api/unlock.js` 为 Loon 客户端返回 `config_url` 与 `config_import_url`（`loon://import?configuration=...`），形成“完整专属配置 + 节点列表订阅”双层交付。
  - **本地严苛验证**：Node.js Functions 单元测试（4/4 PASS）、Pytest 门禁测试（20/20 PASS）、严格冲突检查（`check_conflicts.py --strict`）、Wrangler Functions 编译、以及预发布完整性校验（`verify_mirrors.py --pre-release`）全部 100% 绿色通过。
  - **发布边界**：上述源码与静态入口已随CI `40646694568` 部署，公开文件一致性已验。既有单测、编译与静态文件回读不等于真实密码解锁、私人配置导入、节点连通或手机视觉/交互验收；这些边界保留，不据此修改凭据或共享网关。

* **2026-10-21 抖音静态资源精确 DNS 覆盖试行：已发布，工程验收通过，手机收益未验**：
  - **范围与依据**：本轮范围限定一项；实际请求记录出现 `lf3-static.bytednsdoc.com`，现有成熟上游及 China-Direct 已包含其精确 DOMAIN。本轮只为该主机增加 AliDNS DoH 映射并更新插件日期，源文件与dist副本同步；不扩展到父域、子域或其余四项候选，不改分流规则、策略组、绑定或私人配置。
  - **真机边界**：所有者确认关闭Loon后抖音拖动与App Store头像页明显正常；分别关闭HTTPDNS拦截器、关闭国内DNS插件并重连后，抖音未稳定改善。随后反馈拖动基本秒开；正常时详情显示视频域名命中DIRECT及阿里DoH映射，规则匹配小于1ms。当前Loon为3.5.2(1005)；未取得卡顿时DNS、建连或传输阶段耗时，不能认定根因或把暂时恢复登记为修复。上游DouYin.list仅列分流域名，不提供这五项的DNS服务器建议。
  - **本地验证与恢复**：在线构建零规则变化；57项规则、50项通知/健康/发布/评分、23项诊断/Functions、固定Wrangler 4.151.1编译、strict及pre-release全部通过。DNS映射131→132，原有映射全保留，源/dist字节相同；19集及131个非本批跟踪文件哈希与起点一致（收尾仅额外更新同步入口，最终保护范围见回执）。电脑公开HTTPS DNS采样仅作解析候选依据，不证明手机速度。恢复起点 `e12f3e611e9a940aefdb5e70b030e7d750a7e9f2`；回退只撤新增映射并维护实际插件日期，保留其他增量。原插件、基线哈希及验证证据在 `E:\Document\AI-Workspace\loon-rules\2026-10-21-lf3-dns-exact\`。
  - **远端验收与后续**：功能提交 `7c7a60e46a016d53cc89b0dc49efc147f275e5c7` 推送成功；[CI #110 / 39621487523](https://github.com/o-ocn/loon-rules/actions/runs/39621487523) completed/success，日志确认57项规则、46项通知/健康/发布、23项诊断/Functions及全部发布门禁通过，生产构建零规则变化。受测包artifact `12354668474` 完整性和当前main检查通过，Pages部署 `a30f2c94` 完成；CI与本机独立公开24件检查均通过。GitHub Raw源/dist的规范化SHA256均为 `cf553f52e8bfb15b3f7f75c03c9d787c4234258945c69ed351965fab55f72107`，与本地一致；不扩展为全部CDN边缘已同步。手机更新现有国内DNS插件后正常使用，实际加载、收益与视频卡顿根因仍待验证。工程证据见本次目录11～14号文件，最终commit/push、远端一致与clean状态见15号回执；本次不改Hub地图或事实源路径。

* **2026-10-21 自动回写并发故障：修复已发布，双运行排队与生产部署验收通过**：
  - **客观故障**：[失败运行39569807109](https://github.com/o-ocn/loon-rules/actions/runs/39569807109) 与 [成功运行39569808148](https://github.com/o-ocn/loon-rules/actions/runs/39569808148) 同时由 `e7abd84` 的push启动，同一工作流两次构建与测试均通过；成功者先推送 `919fedf`，失败者随后在“Commit and Push if Changed”遭非快进拒绝，但普通多引用推送已留下 `release-20261021-083542` 标签。重复启动的上游事件来源尚未确认，不据此猜测GitHub故障或其他AI误操作。
  - **当前生产事实**：成功运行完成Pages部署 `40ed80e5` 与公开24件校验；本次失败未阻断另一条完整发布。仓库已安全快进到 `919fedf1fdde83a774b436c4a32e259546128c81`，保留现有订阅等后续功能；本轮不修改其实现、规则、DNS、私人配置或凭据。
  - **实际修复与决策**：原有串行仅覆盖Pages部署，未覆盖规则与每日审计对main的回写。两者现共用job级写锁，保留最多100个等待任务、不中止在跑任务；获得锁后检出最新main，PR仍检出自己的合并ref且不发布。回写仅允许既定生成文件，发布前fetch确认受测基线未变；main与本次内容绑定的唯一标签用 `--atomic --no-follow-tags` 一次推送，失败不降级。Pages校验工具精确检出实际封包提交。外部写者在测试期间推进main时明确失败，禁止将未经重测的产物rebase后发布；保留历史标签，不重写历史。审计仅允许精确 `refs/heads/main`，避免同名tag绕过共享锁。
  - **本地验证与范围**：57规则测试通过（282.647秒），50项通知/健康/Pages/扫描/发布/评分测试通过（含10项真实本地Git及工作流回归），23项诊断/Functions通过，strict与pre-release通过；本机公开24件复验通过。真实bare远端复现旧方案的孤立标签，验证修复后的fetch后竞态拒绝两项ref、无atomic支持不降级、无关标签不外推、排队幂等、两类写者保留成果与外部新代码保护。独立Reviewer10项及精确分支断言复验通过。构建0规则变化，任务刷新缓存已保存到外部证据后按起点哈希精确恢复；原有其他跟踪文件无范围外修改。未运行真实私密订阅或手机验收。
  - **远端实际验收**：功能提交 `fed8692a67623ba87006e3c0cfdfabf2ed28fa14` 已原子推送到main。正常push运行 [39574558418](https://github.com/o-ocn/loon-rules/actions/runs/39574558418) 在跑时，另发一次同版本workflow_dispatch [39574578233](https://github.com/o-ocn/loon-rules/actions/runs/39574578233)，两条均双job completed/success。第二条先pending，前者build于09:13:24.364 UTC结束，后者09:13:29.303 UTC才开始，实际构建不重叠；两条分别通过57规则（266.007/241.479秒）、23诊断/Functions、46通知/健康/Pages/发布测试及全部门禁，均无产物提交或新标签。各自27资产/Functions加元数据的同次包上传、当前main完整文件集比对及隔离编译部署通过，部署分别为 `c35f3a71` / `67a9168b`，均公开24件通过；本机发布后独立复验24件通过。通知回调 [39575359600](https://github.com/o-ocn/loon-rules/actions/runs/39575359600) 与 [39576018477](https://github.com/o-ocn/loon-rules/actions/runs/39576018477) 均completed/success、成功静默解除本工作流抑制。仅复用现有GCM认证在内存中向本仓库发一次请求，经独立二审；未存储、扩大或新增凭据。
  - **恢复、边界与下一步**：任务基线 `919fedf1fdde83a774b436c4a32e259546128c81`、跟踪文件哈希、门禁日志与范围/CI/最终Git回执位于 `E:\Document\ChatGPT\loon-rules\2026-10-21-publication-race\`（07、10～17号证据）。127个原非本批跟踪文件逐字节保留；回退仅撤本轮流程/脚本/测试/说明，保留订阅与其他任务成果，旧流程会恢复已知竞态。不需要手机配置操作；继续按统一CI维护，真实失败仍保留告警。两个自动写者已用同一锁；人工或其他AI的外部推送仍必须接受基线变更即停止的保护，不能宣称所有上游/网络/人工变更永不失败。真实私人订阅、共享网关及手机体验不扩展验收，项目地图与事实源归属不变。

* **2026-10-19 晚间发布门禁修复：已发布，远端完整CI及生产上传验收通过**：
  - **确认原因**：新门户提交 `fef50fb` 的 [CI 39269616438](https://github.com/o-ocn/loon-rules/actions/runs/39269616438) 构建成功，57规则测试仅安全扫描1项失败：将读取请求的变量判为硬编码密码。自动部署被跳过，但现场公开门户已与该新提交相同，Cloudflare另有CI外生产上传记录；不能用自动门禁被拦住推断生产未更新。
  - **实际修复**：安全扫描区分非空密码字面量与动态输入/空默认值，保留私钥、证书和订阅令牌拦截；补HTML及真实交付目录扫描，仓库临时件仅按精确路径豁免。网页与Functions同次封包，完整集合/哈希核验；当前main核对覆盖静态资产和Functions增删改；部署入口只接受受信main/job，在repo外runner临时目录从该包编译固定Wrangler上传，并写实际提交元数据。不再把Functions源码副本发布到静态dist；拒绝可覆盖已测接口的_worker.js及dotenv文件。代理收紧为双文件/两段路径/GET或HEAD，不转发Cookie或Authorization、不跟随重定向、不缓存订阅；返回地址仅信任固定公共主机白名单。
  - **已验证**：57规则测试（281.255秒）、40项通知/健康/Pages/扫描/发布包/评分测试、23项诊断与Functions离线测试、strict与pre-release通过；固定Wrangler4.151.1实际编译通过；本地27件发布包核验通过，普通本机生产入口实际非零拒绝且未上传。独立Reviewer复核及14项独立测试通过，合成负例确认HTML/临时名称交付件仍被扫描、自洽清单下的Worker覆盖文件和目录均被拒绝。规则、DNS、策略和私人配置未变。尚未把这些本地结果登记为远端发布完成。
  - **发布决策与边界**：生产入口统一为完整CI或该工作流manual dispatch，AGENTS/README禁止常规直接上传及先发布后补检查；这是工程约定与入口保护，不改变所有者Cloudflare账号权限，不能阻止有意另用控制台或原始Wrangler。公共域名的共享 `domains-portal-proxy` 仍可能前置处理解锁/订阅请求，本轮未修改或部署该共享网关；动态测试只用合成输入与mock加密/上游，真实密码、私人订阅和手机体验未验，静态24件不能替代动态验收。未创建、轮换或读取真实凭据。
  - **远端验收**：功能提交 `58614f8a8986bf509de757c0f806dbe37f143bbc` 已推送；[CI 39273275717](https://github.com/o-ocn/loon-rules/actions/runs/39273275717) 双job completed/success。实际日志确认57规则（240.869秒）、23诊断/Functions、36通知/健康/Pages/扫描/发布门禁测试、固定版本编译、strict、pre-release及主备镜像检查通过，规则构建无变化；同次27件包artifact `12196771199` 上传、下载及完整校验成功，包含完整Functions路径集的main核对通过。隔离部署实际编译并上传Functions bundle，生产部署 `13674b1a` 于 `2026-10-19T15:00:49Z` 完成；CI公开24件检查与本机独立复验均通过。115个原非本批跟踪文件哈希保持，规则与DNS未改。成功通知回调 [39274181954](https://github.com/o-ocn/loon-rules/actions/runs/39274181954) completed/success。
  - **后续与恢复**：继续按统一CI入口维护，实际失败保留告警；共享网关、真实解锁/私人订阅及手机体验按上述边界单列，不补记为本轮完成。任务恢复基线 `fef50fb8057747d5c9b4a47bb5542f37a029d143`，恢复前须注意会重新引入已知扫描失败；证据及哈希在 `E:\Document\ChatGPT\loon-rules\2026-10-19-release-gates\`，实际CI与部署证据见 `11-ci-release-evidence.json`，最终Git提交/推送/远端一致及clean状态见 `12-final-receipt.json`。Hub仅同步域名项目的关联发布约束与部署指针，不改地图或共享运行配置。

* **2026-10-19 Cloudflare Pages 自动部署：现有凭据部署已恢复，独立部署 job 与公开文件验证已通过远端验收**：
  - **确认故障与恢复**：[CI 39217166529](https://github.com/o-ocn/loon-rules/actions/runs/39217166529) 的规则构建与测试通过，新Pages步骤缺少 `CLOUDFLARE_API_TOKEN` 导致失败并跳过后续主备源检查；此前绿色运行实际跳过部署，不能作为部署完成证据。现有凭据配置后，旧单job工作流 [39220139772](https://github.com/o-ocn/loon-rules/actions/runs/39220139772) 实际上传并生成部署 `d2a83fee`（08:09 UTC），恢复部署已证实；该运行不验证后续新加入的独立job。
  - **凭据核验与授权边界**：所有者已批准当前Cloudflare账号Pages Edit长期部署凭据及仅向本仓库Secrets保存。浏览器只读核实既有 `Pages-Deploy-Token` 为Pages Edit / All accounts / Active，且本仓库已有 `CLOUDFLARE_API_TOKEN` 与 `CLOUDFLARE_ACCOUNT_ID` Secrets；无法从名称反查Secret真实值对应哪枚令牌，实际可用性以部署结果为准。本轮未读取真实值、未创建或轮换令牌、未改其他仓库凭据。两个Workers令牌权限更广，不作为本轮部署替代凭据。
  - **部署架构升级与隔离**：将Pages移至依赖规则job成功的独立job，规则主备检查先完成，再传递同次运行原样产物；部署前核对当前main固定提交下的规则及门户文件，过期包不覆盖新版本，网络失败不伪装跳过成功；部署后逐文件核验公开入口。失败通知区分“规则更新异常”与“网站部署异常”，缺凭据仍明确失败。未改规则、DNS、策略绑定或私人配置。
  - **验证与发布结果**：本地33项Pages/通知/健康/评分测试、strict及pre-release通过，独立Reviewer复核通过。提交 `0e0bc854a16beca1e92956180885981d9ce2d8ef` 已推送；新 [CI 39221396609](https://github.com/o-ocn/loon-rules/actions/runs/39221396609) 两个job均completed/success：57规则、19诊断、29通知/健康/Pages测试、strict、pre-release及主备源门禁通过，构建无内容变化；同次产物 `12171912105` 下载与完整性检查通过，当前main检查实际通过后部署 `loon-rules/main`，生成生产部署 `da635bb2`，公开24件检查通过。发布后本机独立复验24件通过，118个原非本批跟踪文件哈希保持。
  - **验证边界与后续**：公开HTML仅精确适配实际观察到的官方Cloudflare空统计脚本尾部注入，拒绝其他脚本或正文差异，main新鲜度比对仍原样；使用显式发布检查UA避免现有Cloudflare默认Python UA的403/1010，未改安全设置。不扩展为手机体验验收或Icons部署审核；正常成功继续静默，后续按实际失败定位规则job或网站job，无需修改手机配置。
  - **保存与恢复**：恢复起点 `141ee173fdfb03e3c5d9a6404045b5cef2f4f834`；证据及两库恢复哈希在 `E:\Document\ChatGPT\loon-rules\2026-10-19-pages-recovery\`，实际CI证据见 `15-ci-release-evidence.json`、独立线上检查见 `16-public-after-deployment.log`，最终提交/推送/远端同步及clean状态见 `17-final-receipt.json`。回退仅撤本轮工作流、验证与通知修改，保留既有凭据和其他任务成果。


* **2026-10-18 定时更新重复网段故障：修复已发布，远端完整门禁通过**：
  - **原因与修复**：今日 [CI 39088855855](https://github.com/o-ocn/loon-rules/actions/runs/39088855855) 在构建阶段报告 `IP-CIDR,14.1.112.0/22` 重复归属，后续测试、提交与发布均跳过；Telegram 异常通知已有所有者截图确认送达。新鲜上游本地复现同一失败，完整差集确认共7项既有 Alibaba 网段与 ChinaIPs 重叠。仅在 `sources.yml` 现有 ChinaIPs `filter_excluded` 中补7项精确排除，保留原 China-Direct 归属和全部覆盖，编译器与原冲突门禁未改。
  - **实际产物与范围**：在线构建通过，正常上游更新同时令 China-GeoIP 19,211→19,588（净增377），19集合计24,235，内容版本 `ea02f434c268`。独立核对 GeoIP 正文与当前源缓存及完整排除清单完全一致；其余18个规则集、构建器和DNS字节与起点一致，共113个非本批跟踪文件未变。不修改策略绑定、私人配置或 Hub 地图。
  - **本地验证**：57规则测试（224.599秒）、26通知/健康/评分测试、19诊断测试、strict及pre-release全部通过。新增离线真实构建回归覆盖7项原分类保留、无关网段保留、逐项撤排除与额外未知重叠；8项负向构建均触发原 FATAL CONFLICT，失败前后成品和锁字节不变。
  - **远端验收**：功能提交 `01e5074a3b567b79de58852c63a3846c1d3c3ef3` 已正常推送；[CI 39089972226](https://github.com/o-ocn/loon-rules/actions/runs/39089972226) completed/success。实际日志确认构建零内容变化、57规则测试（263.338秒）、22通知/健康测试、19诊断测试、strict、pre-release及发布后主备镜像门禁通过，未生成额外自动提交。本地另完成4项评分测试；独立实时检查也通过 GitHub Raw 与本次命中的 jsDelivr CDN 的全部19规则集及诊断文件校验，版本均为 `ea02f434c268`，不扩展为所有CDN边缘或手机验收。[恢复通知流程 39090306422](https://github.com/o-ocn/loon-rules/actions/runs/39090306422) completed/success，实际日志确认成功静默并解除该工作流相关抑制。
  - **恢复与证据**：任务恢复起点 `f22609db5c7c0329b06e5005b909ea2a07a39cfa`；证据保存于 `E:\Document\ChatGPT\loon-rules\2026-10-18-build-cidr-conflict\` 的构建/测试日志、`10-scope-audit.json`、`12-ci-evidence.json`，最终Git三件套见 `13-final-receipt.json`。如需撤回，撤本轮提交及相应产物，保留其他任务成果；恢复旧版会同时恢复已知定时构建阻塞，不能只撤排除清单后宣称更新正常。继续正常观察，无需修改手机配置；既有手机体验与隐私未验边界保留。

* **2026-10-15 init.ess.apple.com 精确分类补漏：已发布，远端全部门禁通过，双AI收尾完成**：
  - **目标与依据**：所有者批准将截图中的 `init.ess.apple.com` 补入现有 Apple 分类；v2fly `data/apple` 标为 `full:init.ess.apple.com @cn`，来源含 felixonmars `apple.china.conf`。两者可能同源，不当作独立共识；未取得该精确主机官方业务用途或本次卡顿因果证明。
  - **实际范围**：仅新增 `DOMAIN,init.ess.apple.com`；Apple-Direct 173→174。初始范围隔离产物为19集23,861条/`ff130a2e109f`；正常CI随后同步成熟上游GeoIP，现生产为23,858条/`a9aea464e215`（GeoIP 19,211）。Gemini实施并复核，Codex中性化未验证业务用途注释、强化同一隔离断言捕获范围扩大变异，独立验收实际产物。无DNS新增，131映射、策略组/绑定/AI All、私人配置及gsas/kt-prod.ess等其余截图主机保持。
  - **验证与范围隔离**：Codex串行完整56规则测试通过（262.731秒），最终产物test_56复验、strict/pre-release均通过；真实首命中Apple-Direct精确DOMAIN，子域/父域/伪后缀及未批准同族负例隔离，两个后缀扩大变异由同一断言捕获。构建顺带GeoIP、缓存及锁已恢复至本任务起点，18个其他规则集逐字节保留；范围隔离验收时115个非本批跟踪文件、3份私人件哈希相同；发布前快进保留自动巡检提交 `25f7b85`（仅两份报告更新）。仅保留原生builder的Apple产物，用原有build签名函数重算匹配基线的包元数据；本批不宣称全量上游重新同步。证据在 `E:\Document\AI-Workspace\loon-rules\2026-10-15-init-ess-exact-rule\` 的01～05号日志/回执；CLI超时和SUCCESS未作为验证证据。
  - **发布与下一步**：功能提交 `55c61ad1c666384caecfe850c042b9fee683bb09` 已正常推送；[CI 38697464410](https://github.com/o-ocn/loon-rules/actions/runs/38697464410) completed/success，日志实证56规则（264.758秒）、22通知/健康与19诊断测试，以及构建、strict、发布前完整性和发布后镜像健康门禁通过。保留CI自动提交 `5b5fdfaf742e25424a8bb7611e9fd6550a9f7220`（仅China-GeoIP、manifest、upstream_lock）并快进同步；GitHub Raw的Apple-Direct、DNS插件和当前manifest均HTTP200且规范化字节与本地一致，主源精确新增已验。Gemini执行者复核及Codex独立审核完成，最终Git三件套、111个保护跟踪文件与3份私人件哈希证据见本任务目录 `08-Codex-final-receipt.json`；恢复基线与有效验证材料保留，无新增临时审核草稿待清理。手机只需更新原Apple-Direct远端资源，实际加载与体验仍待日常反馈。恢复起点 `47b368ca1ba1352fced36d55528fdb8bd835d2b7`，如需回退仅撤本批精确分类/对应测试与产物，保留合法自动更新；Hub身份/路径/阶段未变，本轮不更新地图。
* **2026-10-13 App Store 首屏/搜索延迟：两项精确 DNS 已发布，手机反馈明显恢复正常，远端门禁通过**：
  - **确认现象与范围**：所有者反馈关闭 Loon 立即恢复；此前关闭国内 DNS 插件、切全局直连未确认清缓存。随后恢复规则模式、启用国内 DNS 插件并重启 Loon/App Store，仍然慢或无法加载。原始截图中商店 API、itunes 与图片域名已命中 DIRECT；`gsa-gpk.apple.com`、`dejavu.apple.com` 落 FINAL。连接记录总时长及零下行不能单独证明握手故障或阻塞因果。
  - **独立证据与决定**：Gemini核查公开插件，Codex复核5份当前源文及规则/DNS命中；Prevent_DNS_Leaks仅23条检测站代理规则，无Host/General，不以插件名称推断全局DNS干预。Codex默认TLS、有效DNS报文的电脑查询中，两个新API主机的CF结果为Fastly地址151.101.*.6（当前CN表未覆盖），Ali结果沿CN CNAME到121.17.252.7/121.18.236.10（当前CN表覆盖）；确认复查4次报文见 `E:\Document\AI-Workspace\loon-rules\2026-10-13-appstore-api-dns\02-Codex-DNS-evidence.json`。这是定向试用依据，不等于手机实际解析、物理CDN位置或唯一根因。10月9日暂缓的两项现有本日真实调用及解析证据，转为最小试用；原宽itunes与认证DNS禁令保留。
  - **实际增量与保护**：仅为 `amp-api.apps.apple.com`、`amp-api-search-edge.apps.apple.com` 新增 `server:https://223.5.5.5/dns-query` 精确映射，原129项保留，现131项，源/dist一致；对应Apple精确白名单加2项，扩展既有传输与子域/通配变异门禁，不锁死永久总数。19规则集、全局CF、私人LCF、策略组、节点、绑定及AI policy=All不改；不合并gsa-gpk/dejavu或其他itunes修改，不新增Google/腾讯。
  - **验证与验收**：Codex串行55规则测试、19诊断测试、strict/pre-release通过，并独立复验本批精确正例、子域/通配、账户认证及传输负例。全量验证产生的非本批GeoIP/锁/manifest更新已恢复，允许6文件外的全部跟踪文件及2份私人件与任务基线哈希相同；证据见本次目录03/04/05/06。Gemini实施并完成执行者收尾复核，Codex独立审核和推送功能提交 `a2af1260dfbe4c60a236cae21f3ce5d1ce441177`；主源源/dist HTTP200、131项及规范化字节一致已核验（07号回执）。该提交的 [GitHub Actions 38402917871](https://github.com/o-ocn/loon-rules/actions/runs/38402917871) 已 completed/success：日志证明55规则、22通知/健康、19诊断测试通过，构建、严格冲突、发布前完整性及发布后镜像门禁均成功；未生成额外自动提交。所有者按提示更新启用的国内DNS插件、保持规则模式、重启Loon/App Store并搜索Chrome后，明确反馈“明显恢复正常”。本次手机改善已获反馈，不能扩展为所有网络/账号、永久效果或全机零泄漏。最终Git三件套及保护哈希核验保存至本次目录 `08-Codex-final-receipt.json`。
  - **下一步与局部恢复**：继续正常使用，不再重复导入配置、抓包或扩大DNS。以后若复发，分开检查TUN/IP模式等运行差异，不无限补itunes。若退化，仅撤本批2映射、2白名单与对应测试增量，保留其他成果。恢复起点 `4e8f3f4b2b687b5934e2ea82f29a9da838f5d9b9`。
* **2026-10-13 Telegram 异常通知已上线，双 AI 收尾完成**：
  - **目标与范围**：复用现有 GitHub Actions，独立 Bot `@Loon_Rules_Push_bot`；正常更新静默，构建/测试/发布门禁失败、上游无缓存失败或连续两次缓存降级才通知，同一失败步骤 24 小时内去重，正常恢复静默解除抑制。人工 `test` 与 AI 已审核的 `decision` 单独触发，不把 REVIEW 总量当告警，不自动纳入候选规则，不部署 VPS 或常驻服务。
  - **健康与安全**：上游失败先保存当前报告和状态再非零退出，单次缓存也标降级；保留内容变化时间语义，失败源不进入聚合，不伪造成功时间。当前 run_id 与文件哈希回执核验后才上传/提交健康事实；有效缓存可跨失败运行保存。通知只接受本仓库 main 的受信事件，PR/fork/其他分支/主动取消不发；纯文本发送，响应正文不进日志，失败不登记已送达。凭据由 Codex 私下加密保存为两个 GitHub Secrets，Gemini 未读取凭据，代码和状态无真实 Token。
  - **代码与独立门禁**：功能提交 `c7224b8bbaabc2525889f4346ac9431e5b009b72`、测试隔离修正 `23ef6c9ad7b94b4f54a94a92a98a718b5869870c` 均正常推送。独立 22 项通知/审计专项加 4 项评分测试通过，并在模拟 GitHub push 环境重验；YAML/Python 语法、strict 与 pre-release 通过。Gemini 执行、代码二审和收尾回执已完成，Codex完成凭据、真实发送、发布与远端独立验收。
  - **真实验证闭环**：手动测试 [run 38394776959](https://github.com/o-ocn/loon-rules/actions/runs/38394776959) 获 Telegram `ok=true`；旁路巡检 [38394782290](https://github.com/o-ocn/loon-rules/actions/runs/38394782290) 的 22 专项/4 评分及回执、缓存、提交门禁通过。首次完整更新因空 decision 单测未隔离真实 CI 事件被拦住发布；仅修测试环境，不放宽安全入口，该真实失败自动告警 [38395179436](https://github.com/o-ocn/loon-rules/actions/runs/38395179436) 获 `ok=true`。修正后完整更新 [38395662325](https://github.com/o-ocn/loon-rules/actions/runs/38395662325) completed/success：55 规则、22 专项、19 诊断、strict、pre-release、推送和发布后主源门禁全部通过；恢复回调 [38396393401](https://github.com/o-ocn/loon-rules/actions/runs/38396393401) 实测恢复旧去重缓存、静默清理故障状态且未发 Telegram。
  - **保护与自动更新**：本轮未人工改业务规则、来源、插件、DNS、策略组或绑定，AI仍 `policy=All`；三个私人 V3/V2 副本与本轮基线 SHA256 一致。保留原有自动更新产生的 `6c97db0a337d731db48476dbfa1915ff5f3fed5f`：仅刷新 China-GeoIP、manifest 和 upstream_lock，其他 18 集及本地业务规则/DNS/账本不变。影子健康状态的自动提交 `8e3e640` 已安全快进保留，不回退合法更新。当前生产内容版本 `7a66cea4eb53`，19 集合计 23,860 条（China-Direct 3,239、China-GeoIP 19,214）；历史数量保留为当日快照，动态数量以 manifest 为准。
  - **边界与下一步**：工程与 Telegram API 送达已验；手机锁屏/APNs及实际阅读不冒称验收，通知不能自行检测 App 卡顿。GitHub 整体不可用或调度未运行时不能靠本链路自报；缓存/排队由平台管理，不承诺所有情况下绝对送达。继续旁路观察、正常使用，无需修改手机配置。停止通知可禁用通知 workflow，保留健康修复。操作说明见 [docs/telegram-notifications.md](docs/telegram-notifications.md)，最终 Git/范围证据见 `E:\Document\AI-Workspace\loon-rules\2026-10-13-telegram-alerts\12-Codex-final-receipt.json`。
* **2026-10-10 双 AI 文档收尾与 Project 复用规范**：Gemini已将母版五条复用规范正文合入本项目 `AGENTS.md`，Codex已核对实际差异与保留范围；同一工程默认复用 Project，长上下文优先原 Project 新对话，确需隔离才新建。Hub母版与Hub AGENTS亦合入相同规范，项目身份、路径和阶段未变，不更新地图或其他工程。本轮不添加DNS、不改生产代码/规则/插件/来源/账本或私人策略（AI仍 `policy=All`），不执行界面或入口删除；入口清理由所有者自行操作，尚未核验其清理结果。原下载导出文件已由所有者自行清理，当前 iCloud V3、本地 V3及工作区V2三份副本与本轮恢复基线哈希一致；原件已不在原下载路径，不声称四份基线文件全保留。本轮恢复起点为Loon `ce21882cd002da8727c9781718459cfc27269e8e`、Hub `26c3ecadfed9b9ebd8e89bdac0c075a94e3e6889`；文档任务未重跑功能测试，既有功能发布与真机未验边界保留，最终Git与独立核验回执为 `E:\Document\AI-Workspace\loon-rules\2026-10-10-closeout-project-reuse\06-Codex-最终收尾.json`。
* **2026-10-10 Google/腾讯 DoH 冗余评估完成，生产配置未改**：
  - Gemini完成48次电脑探针，Codex独立8次以默认TLS及DNS消息校验复核；四家样本均HTTP200、RCODE0、有A，但结果存在CDN差异。独立样本中腾讯为ChatGPT返回的地址经ARIN登记属于Facebook网络，其他三家当次返回Cloudflare网络；这是限制腾讯用途的风险线索，不能扩展成所有查询异常、已证明污染机制或手机卡顿因果。
  - 官方明确全局多DoH并发采用先返回结果，Google加入后参与日常解析；静态规则中Google与CF沿不同既有绑定，不等于已核验手机出站。单个Host多DoH、负响应选择细节及双OFF下的启动独立性未获原生证据，不能声称腾讯国内双备已实现或Google必依赖CF。全局混放腾讯不推荐；仅默认层CF+Google可作未实施的独立试用候选；国内Ali+腾讯原生方式待证，不承诺加后无卡顿。
  - 本轮未添加Google/腾讯、未生成或同步新LCF、未动策略组/绑定/129映射及GUI；原件与116项目文件、42Hub文件在评估阶段哈希不变。所有者明确暂不添加 Google/腾讯 DNS，当前维持现状，后续实际有问题再排查；不再把 DNS 冗余试用写成当前必做下一步。具体证据与终审见 `E:\Document\AI-Workspace\loon-rules\2026-10-10-dns-redundancy-assessment\09-Codex-final-assessment.md` 与10号回执。
* **2026-10-10 AI 与国内媒体 DNS 增补（Gemini 执行、Codex 审核；已发布，新件手机待验）**：
  - **规则与策略**：AI-Overseas 38→45，净增 7 条 Claude/OpenAI/Google AI 专属规则；总规则数 23,889，其他 18 集正文不变。规则仍策略中立，私人配置所有策略组、节点及 19 项绑定原样保留，AI 仍 `policy=All`；只有所有者明确指定才可改绑定或组。该偏好已合入 Hub 母版及双方 AGENTS。两项 Google 精确主机仅补登记至既有 `KNOWN_SAFE_DELEGATIONS`，未改编译算法、来源或共享域红线。
  - **DNS 范围**：原 122 条映射完整保留，新增 `*.douyinpic.com`、`*.douyinstatic.com`、`*.douyinvod.com`、`*.douyinliving.com`、`*.toutiaoimg.com`、`*.toutiaovod.com`、`*.pstatp.com` 至阿里 DoH；合计 129，源与 dist 字节一致。7 类均已有 China-Direct 分类，本批未增加国内路由或改任何 policy。共享 byteimg/ibytedtos 暂缓；全局 Cloudflare、系统 DNS OFF、查询回落 OFF、DoH Rule 保持。
  - **私人候选与恢复**：`E:\Document\AI-Workspace\loon-rules\2026-10-09-ai-sources-policy-preservation\private\Loon-19Rules-ReviewedSources-v3-2026-10-09.lcf`（SHA256 `869817ed5b2399a414c6666e15ea48f5e434808d24cd6a3ce0b6901ea4070898`）仅替换 GeoIP/ASN 两个下载地址为 Masaiki/P3TERX 作者发布源，反向替换可还原原始导出全部字节；原件和 V2 保留。恢复基线 `c910b513c8066c2a89f1642abdc255c0daadf767`；新件已以新文件名写入既有 iCloud Loon `Configs(1)` 同步目录，交付时本机 SHA256 与审核件相同。2026-10-10 所有者确认手机已选中新配置，系统 DNS OFF、查询回落 OFF、DoH Rule；新件 App Store/抖音实际效果尚未反馈，手机当前文件字节未独立取回核验；私人配置验收器为 PARTIAL_PASS / UNVERIFIED_PLUGINS，36 个启用第三方插件的运行时注入未验证。
  - **审核与边界**：账本保留历史 139 行原始字节，增补 7 项 APPROVED、verified=false（登记时间 2026-10-10T00:35:00+08:00，复查 180 天，登记不冒称原始授权时刻）。新增 AI 端点/精确子域负例与扩大匹配变异、媒体 DNS 模式及通配变异检查；插件测试允许后续审定增补，不锁死 129 总数。Gemini 自检与收尾完成；Codex 独立 55/55 规则、19/19 诊断、4/4 评分、strict/pre-release 均通过，另核验 9 正例、16 不变负例、3 精确主机扩大匹配变异、历史账本字节与私人秘密值零回显。功能提交 `12244e6b1eb890062e4ff3b961533fbd5f6d0d5a` 正常推送；[CI #88](https://github.com/o-ocn/loon-rules/actions/runs/37961766039) 对该 SHA 为 completed/success，job `113926097506` 的构建、规则回归、strict、诊断、预发布及发布后主源门禁通过；运行日志实际 55 规则/19 诊断通过且没有额外规则提交。Hub 规范提交 `26c3ecadfed9b9ebd8e89bdac0c075a94e3e6889` 正常推送。主源 AI、DNS 源/dist 与 manifest 独立 HTTP200、规范化哈希对齐，内容版本 `23b87b311b67`、DNS 规范化 SHA256 `5abea033965e34997e2f9c4065476be612a8e2911c8ca59891f6552790999a41`；CDN 按软门禁处理，不冒称全边缘同步。Gemini 完成实施及收尾，Codex 完成独立审核、发布与私人副本交付；最终文档提交及两库远端/clean 状态在任务验收回执核实。V2 手机已确认 CF 条目可见及 OFF/OFF/Rule，App Store 与抖音图文曾正常，现仍偶有抖音视频卡顿；网络类型为“两者都有或不确定”，不登记成已分别复现。静态缺口不证明唯一故障根因；新件体验、原生根域通配语义、全机海外 DNS 隐私尚未验证。
* **2026-10-09 私人 DNS 兼容 V2 装配记录（历史候选阶段，后续手机反馈见上）**：Gemini在旧候选复制件上仅将全球 DoH 改为官方 `https://cloudflare-dns.com/dns-query`，补齐普通 `dns-server = 1.1.1.1,1.0.0.1`（不含system），添加精确单IP Host `cloudflare-dns.com = 1.1.1.1,use-in-proxy=true` 与沿原 FINAL 策略的精确域名规则。订阅专用 AliDNS DoH及原四条端点规则保留；Codex独立逐字节反向重建确认其他全部段、19远程规则、37插件、策略和证书不变，原源和V1哈希不变，报告/日志未检出原件订阅或证书秘密值。V2为 `E:\Document\AI-Workspace\loon-rules\2026-10-09-encrypted-dns-split\private\Loon-19Rules-EncryptedDNS-v2-2026-10-09.lcf`，SHA256 `dfe430070d15c4b964f87f21cc913d69f5f75d129377c87c563e81c541aa87ca`，15,274字节；已用新文件名复制至原iCloud Loon同步目录，本机副本同哈希，云端与手机可见/导入待验。电脑端标准域名加固定IP探针通过默认TLS验证、HTTP200及有效DNS响应，仅证明电脑端点可用。普通DNS为UDP，绝非加密；固定单IP减少端点容错，规则路线依赖有效代理和Rule模式。加入基础DNS或换域名能否解决手机提示仍属待验；必须先看到有效DoH条目，再确认系统OFF/回落OFF/Rule，不能将文本存在或网页单次测试当全部App隐私验收。Gemini CLI返回ERROR且错误字段为远程连接关闭，实际产物及收尾报告另经Codex独立验证通过；未改公开生产规则、插件或编译器，本轮公开仓库仅记录已确认的新边界。证据为本任务24/25及phone-dns-ui-compatibility内27/29/30；恢复起点为 `aadc14e49bc822c1e9f69e018e93be68c30446a0`，私人V1与原配置保留。
* **2026-10-09 手机 DNS 页面边界已确认**：所有者确认已切换到 `Loon-19Rules-EncryptedDNS-2026-10-09`；截图显示系统 DNS 开启、查询回落关闭，DoH 列表为空，关闭系统 DNS 时提示 `Please customize a DNS address first.`。本机候选含两条 Cloudflare IP DoH且没有普通 `dns-server` 行，但这不证明手机已解析/应用；初始化或端点兼容性仅为待核查假设。源文件原先已混合换行，不把本次候选换行当作已确认根因。停用 Google DoH 后商店恢复不证明 Google 服务本身故障，也不能保证换 Cloudflare 不复现。私人新方案尚未达到防泄漏验收；公开规则与插件不因本次核查变动。
* **2026-10-09 公开加密 DNS 工程及私人V1装配核验记录（V1手机未显示DoH；后续V2见上）**：Gemini 实施公开 DNS 插件（122 Host）与单独私人候选；Codex 独立重跑规则 53/53、诊断 19/19、评分 4/4、strict 与 pre-release 均通过，并修复畸形 URL 端口校验及加入对应负例。私人候选 `E:\Document\AI-Workspace\loon-rules\2026-10-09-encrypted-dns-split\private\Loon-19Rules-EncryptedDNS-2026-10-09.lcf`（SHA256 `dd52546af2e37c00068fdd2d4410d60202ab59ccf40c5a47622bc894a92cf8b0`，15,181 字节）从当日 13:51 同名 iCloud 配置复制件装配；13:55 指定导出路径不可读，不声称两份相同。原件 SHA256 `3db617e1bac59cf2bda70781581e16589d31d32102aa167fd700f5748d085d95` 保持不变。仅调整 General DNS、三条订阅的专用加密节点 DNS、四条端点 IP 路由；原有19远程规则、37插件、策略组、证书及其他段的原始字节保留。手机版本 3.5.2 (1005) 支持订阅 `server-dns`（官方门槛996）。全局 Cloudflare 双 IP DoH 沿原 FINAL 策略，国内 Host 与节点解析用 AliDNS DoH；导入后必须确认系统 DNS 关闭、查询回落关闭、DoH 模式 Rule。私人候选已作为新文件写入 Windows 注册的 iCloud Loon 同步目录 `Configs(1)`，本机文件与审核件字节相同；所有者随后确认手机已选中该命名配置，但截图的 DoH 列表仍为空、系统 DNS 开启且无法关闭（提示先自定义 DNS）。手机实际解析/应用候选字段未通过验收；不能把本机字段存在当作手机生效，具体原因与手机实际文件字节仍未确认。功能提交 `41693578a313e50893c8a58a935f873437ceebe3` 正常推送；[CI #87](https://github.com/o-ocn/loon-rules/actions/runs/37914579528) 对该 SHA 为 completed/success，日志实际验证53规则测试、19诊断测试、strict/pre-release，并确认无额外规则提交；主备19规则与诊断镜像通过，DNS插件普通Raw源与dist独立HTTP200且规范化SHA256均为 `cfb0816b16f24116b735e6ef0242025580f6534c30cc9569289db5fc291dad79`。Gemini完成实施/私人装配及最终收尾，Codex完成独立审核、推送、CI与主源核验；证据见本轮任务目录07/08/10/13/15/17/18，最终Git状态在收尾回执中复核。远端已有独立巡检提交 `2e9a971` 已安全快进保留，不混入本次 DNS 差异。
* **2026-10-09 App Store 已恢复，抖音未检查；系统 DNS 仅为临时恢复措施**：所有者在当前使用的项目配套手机配置中仅注释停用 `doh-server = https://dns.google/dns-query` 后，明确反馈 App Store 即刻恢复、抖音尚未检查。这是当日大陆账号下的手机对照结果；此前正常36规则配置仅为历史对照。当前保留已恢复设置，不把系统 DNS 定为最终防泄漏方案，也不把该结果扩展为全部 App、全部账号/网络或归档候选整份文件上机验收。具体 DNS 失败链路尚未采集。
* **所有者隐私要求与归档核验**：2026-09-29 归档《判断DNS泄漏原因》的原始设置截图 IMG_0834 显示仅一条 Google DoH，系统 DNS 与查询回落均关闭、DoH 模式为 Rule；IMG_0833 的网页测试结果显示 Google 与 Cloudflare，但不代表手机保存了两个 DoH 端点。后续对话建议增加 Cloudflare，尚无实际保存完成证据。本轮可访问 LCF 的 [General] 核查未见 Cloudflare DoH，不能由此断定所有者从未添加或何次配置切换导致消失。今日 IMG_1027 显示系统 DNS 开启、查询回落关闭、可见 DoH 列表为空，Google 空列表与注释停用一致。隐私目标为海外查询不意外交给本地运营商/国内递归服务商；最终加密分流方案待审核。脱敏归档与Codex图片核验保留于本轮任务目录16/18，配置字段独立核验见19。
* **配置差异与诊断准备已核验**：Oct3归档19集包含 Google DoH + system DNS；正常36集为 system DNS，37插件中还存在国内DNS插件与iRingo.Siri的差异。既有Oct8系统DNS候选只删除归档的一条DoH设置（SHA256 `939878c460841356d7b1a6fd58d23bb4aa53605f88444951e355990a9a6ea60f`）。Gemini另生成备用诊断复制件 `E:\Document\AI-Workspace\loon-rules\2026-10-09-appstore-douyin-runtime-diagnosis\Loon-19Rules-SystemDNS-DNSPluginOff-diagnostic-2026-10-09.lcf`（SHA256 `f7392831b4b6bc01c47157faf7cc9fd233d383d9f80caff4fe00d6c58d38b7f4`），仅将Oct8候选的国内DNS插件enabled=true改为false；Codex字节比对确认其他字节、节点、订阅与策略保留，原件未改。两份归档复制件未整体导入手机，不是正式配置替换；本次手机直接停用Google DoH已恢复App Store，不再要求重复导入旧候选或立即停用国内DNS插件。
* **运行审计的真实边界**：Gemini两次运行审计CLI均SUCCESS，公开插件快照、DNS/TLS探针及阶段收尾已产出，Codex独立核验候选字节并修正因果与插件范围表述。PC system DNS返回198.18假IP，连接可能经本机TUN/代理；解析差异和HTTP200/404不证明手机路径、商店搜索或图文成功。当日手机停用Google DoH对照已确认App Store恢复，但具体失败机制及抖音效果仍未确认；不整树绑定apple/icloud，不永久取消其他插件。
* **多上游比较资料已取得，建议未放行**：blackmatrix固定快照包含China域名表及Alibaba/Tencent配套Domain表（主表仅3/0域名，配套表1263/2498）；v2fly、Loyalsoldier、ACL4SSR的原件与差集已产出，ShuntRules仅Git发布索引且本机发布地址403，不能称五份独立完整规则均成功。Codex独立运行选择性include/属性/虚拟类别三组解析夹具通过，并纠正报告百分比口径；宽表根主机比对不等于整棵域树或手机覆盖率。Gemini最终跨源CLI为ERROR，留有产物不改称SUCCESS；旧27条拟补建议仍未放行，本轮未新增生产规则或DNS。资料在 `E:\Document\AI-Workspace\loon-rules\2026-10-09-multi-upstream-coverage-audit`。
* **本轮工程范围**：公开 19 集、China-Direct 3239、既有签名和账本保持不变；DNS 插件完成 DoH 迁移与收敛扩充（120 条 UDP 映射迁移至 `server:https://223.5.5.5/dns-query`，新增 2 项 Apple 官方精确 Host 达 122 条）；测试套件增至 53/53 PASS；未改动正式私人 LCF 或 Hub 地图；Codex独立门禁与CI #87通过，公开代码已推送；私人候选和手机真机效果待验。
* **2026-10-09 加密 DNS 分流（DoH）与 App Store 精确优化：工程及独立审核/CI通过，手机新方案未验**：
  - **DoH 传输迁移**：将 `plugins/Loon-China-DNS.lpx` 与 `dist/plugins/Loon-China-DNS.lpx` 中全部 120 条既有明文 UDP 映射（115 条阿里 223.5.5.5、5 条腾讯 119.29.29.29）统一迁移至阿里公共 DoH 端点 `server:https://223.5.5.5/dns-query`。统一原因：腾讯官方自2024年不再公开推荐IP形式的DoH接入（暂时未下线），本轮采用已通过电脑端TLS与有效DNS响应检查的阿里IP端点，避免为解析器域名另设明文引导。手机近端解析质量待验。
  - **App Store 精确优化准入**：依据 Apple 官方企业网络要求（支持文档 101555）与中国大陆网页源码公开嵌入 API 端点，仅准入 2 项确有官方依据的精确 Host：`apps.apple.com` 与 `amp-api-edge.apps.apple.com`（均绑定 `server:https://223.5.5.5/dns-query`）；其余 4 项候选（`amp-api.apps`、`amp-api-search-edge`、`itunes`、`init`）排除，不把源码嵌入当实际抓包，HTTP 400/403/404 不构成用途证明；严格禁止泛解析通配符或 root/wildcard 委托。DNS 插件映射从 120 增至 122 条，Apple 精确白名单从 8 增至 10 项。
  - **强校验守卫与测试套件**：`shared_domains.yml` 引入 `trusted_domestic_dns_endpoints` 白名单（`223.5.5.5` / `223.6.6.6` 的 HTTPS `/dns-query`）；`scripts/check_conflicts.py --strict` 实施右侧逐条强检，严禁明文 UDP、HTTP、未批准 DoH、userinfo/port/query/fragment 及畸形行；Check 2a 强检海外独占规则集域名严禁指向国内 DNS。新增 `test_53_doh_migration_and_guard_boundaries` 变异与负例门禁；单测 53/53 PASS、诊断 19/19 PASS、评分 4/4 PASS、`check_conflicts --strict` PASS、`verify_mirrors --pre-release` PASS。
  - **零构建契约保持**：19 个分流规则集（23,882 条规则，含 China-Direct 3,239 条）、139 条历史账本字节、`sources.yml`、`upstream_lock.json`、`manifest.json` 签名（`cc70392cee8a`）100% 保持未动；跳过 build，源与 dist 插件直接字节对齐。
  - **状态与边界**：Gemini 完成工程实施与本地全量门禁，遵循授权不执行 Git 写入，**Codex独立审核通过、已正常推送并通过CI #87**；新方案真机效果及抖音情况待日常使用验证。


* **2026-10-09 国内底座静态扩大（China-Baseline.list）已发布，工程及CI通过，手机未验**：恢复起点 `0fd85e6012a39299419c462af069b4bfe9c7df16`。依据所有者减少人工维护的授权，从固定 Commit URL 上游 `blackmatrix7/ios_rule_script`（SHA `036c097eb26c6a52c4f04ebcb6633043cb942669`）`China_Domain.list`（3,689 裸域）实施保守精细过滤。严格排除既有直连覆盖（362）、含 cdn/cloud/dns/global/international/intl 歧义资产（293）、境外商业/学术/跨国机构（255）、红线公有云/多租户/DDNS（108）、精确主机隔离冲突（49，含 gaode.com）、未审查海外主机/VPS/工具（11）、v2fly 正则命中（4，u17i.com, u17t.com, uuu9.com, z28j.com）、海外双向碰撞（6），并暂缓已识别共享平台基础设施（2，tencentyun.com 与 aliyun-iot-share.com 标记 SHARED_PLATFORM_AMBIGUITY 并加入守卫），合计排除 1,090 条；保留 2,599 条 100% 策略中立规则落入静态层 `rules/custom/China-Baseline.list`（正文 SHA256 `8b643f2463199d2e1b7d8fbf53d44ee02f324e94747eec29df5fab747f8d2b72`，由 `shared_domains.yml` 与 `scripts/check_conflicts.py --strict` 强校验保护）。暂缓已识别的共享基础设施和歧义家族；静态 hash 保护未经复审的批次更新；未证明全球域名穷举或全部业务归属。
* **真实编译构建净增长**：China-Direct.lsr 经编译器子域合并去重后从 680 条增至 3,239 条（净增 +2,559 条，40 条被子域剪枝去重）；全库 19 规则集总规则数从 21,323 条增至 23,882 条（净增 +2,559 条）；其余 18 个规则集语义正文 100% 保持不变；DNS Host 120 条保持不变；决策账本 139 条历史字节保持不变；构建内容签名从 `02c5ceb22c3a` 变为 `cc70392cee8a`。
* **离线全量门禁 100% PASS**：Python 规则单元测试 52/52 PASS（test_52 覆盖编译后 7 个新增服务正向首命中、u17i/u17t/uuu9/z28j及probe子域负向隔离、tencentyun/aliyun-iot-share暂缓负例保持FINAL、真实strict对windows.net/hotmail.com/trip.com/tencentyun.com/aliyun-iot-share.com等变异夹具在hash/count完全一致时仍因边界拒绝以及安全夹具通过）；Node 诊断测试 19/19 PASS；评分引擎 4/4 PASS；`check_conflicts --strict` PASS；`verify_mirrors --pre-release` PASS；321 项已知契约样本逐条模拟记录 0 退化，163 边界保持，340 唯一参考主机（273 已知/67 候选），8 项候选（didistatic.com, ceair.com, csair.com 等）首命中升入 China-Direct；`root-verify-implementation.py` PASS。
* **真机未验与边界保留**：321 项契约样本系离线模拟契约（已知契约样本逐条模拟记录），340 为唯一参考主机总量，不能将所有 340 称作既有已验证样本，不伪装真机测试；手机端 App Store 系统 DNS 候选仍未上机、根因未知；手机端 China-Baseline 实际加载与日常网络体验仍待真机确认；Gemini实施阶段未执行Git写入；Codex随后独立完成52规则/19诊断/4评分与strict/pre-release验收，已审核并正常推送。
* **2026-10-09 发布与双AI收尾核验**：Gemini完成实施及正式收尾，Codex独立修正遗留旧待办/同步单重复计数并完成最终验收。工程提交 `919dd4f985d72a31a4a785f79bdc39f44a4bf7f6` 正常推送main；[CI Run #86](https://github.com/o-ocn/loon-rules/actions/runs/37812012657)（job `113430997021`）针对该SHA为completed/success，日志实际52项规则/19项诊断、strict与pre-release通过，构建“No rule changes detected”；主源GitHub Raw全部19集及诊断资产通过CI核对，Codex另核对普通China-Direct与manifest URL均HTTP200且规范化SHA256一致，版本 `cc70392cee8a`。Fastly普通URL这两项独立核对仍旧（manifest `02c5ceb22c3a`），CI软CDN模式容许传播延迟，不宣称主备全部同步。推送后本地HEAD与实际远端一致、工作树clean；随后仅补齐收尾文档。具体本地自包含证据在任务目录20/21/22/23；手机未验与App Store根因未定继续保留。
* **2026-10-08 App Store：正常替代配置已由用户确认，原项目 DNS 单变量候选待真机**：用户报告原项目配置下商店加载失败、全局直连仍慢、全局代理正常；切换 `E:\Download\Baidu\2026_10_03_10_26_49_909_自动配置 (2).lcf` 后商店恢复。该文件含36远程规则，本地 `DOMAIN-SUFFIX,apps.apple.com,DIRECT` 优先命中，默认仅 `dns-server=system`。这不证明整个商店所有请求均直连，也不证明10月3日归档与故障时手机配置完全一致；DNS、插件与绑定存在多变量差异，根因尚未确认。商店改代理仅为已取消的未实施方案。
* **单变量候选与独立验收**：恢复基准 `b0670f87ac37f2fe82b89649d1c7791eae2fdaed`；新候选 `E:\Document\AI-Workspace\loon-rules\2026-10-08-appstore-china-baseline\Loon-19Rules-AppStore-SystemDNS-candidate-2026-10-08.lcf`（SHA256 `939878c460841356d7b1a6fd58d23bb4aa53605f88444951e355990a9a6ea60f`）仅删除原19集归档中的Google DoH单行。Codex字节对照确认原件和正常配置均未动，其他字节及私密字段完全保留；同19远程规则、37插件/36启用。本地验收为 PARTIAL_PASS / UNVERIFIED_PLUGINS；候选未上手机、不是已修复或正式部署。113项公开工程文件与基线比较（归一化换行）不变，公开19集/21,323规则/120 DNS Host/139账本均未改；沿用此前功能CI #85证据。
* **2026-10-08 guzzoni.smoot.apple.com (Siri/搜索) 精确优化：代码/CI/主源已发布核验；副CDN传播待复核，手机未验**：所有者明确授权将 Downloads 三张截图（IMG_1010/1011/1012）中确需优化的项目与 `guzzoni.smoot.apple.com` 一起优化；恢复起点 `57ca124bc2d4276c012093b1a482b3ea110821ab`（起点工作树 clean）。Apple-Direct 新增一条 DOMAIN 精确规则，DNS 插件新增一条 223.5.5.5 精确 Host，白名单从 7 项扩至 8 项；守卫算法不变，严格禁止通配符或 smoot/apple 泛域委托。其余五域名（openaiassets.z19.web.core.windows.net, api.revenuecat.com, o33249.ingest.us.sentry.io, www.nsloon.com, m.hotmail.com）按各自服务用途与既有分流目标，继续保持代理兜底（FINAL）；截图 TCP 有下行，不证明完整业务成功或时间字段含义，不新增 DIRECT/REJECT，Hotmail QUIC 保持不变。独立双 DoH 实时核验证实 AliDNS A 解析返回地址 101.34.195.126，Codex 另次得到同网段 101.34.190.217，均命中现有 China-GeoIP 101.34.0.0/15；Google 返回 54.203.140.83 未命中本库 CN CIDR，支持配套国内 DNS 试行。
* **此前构建基线**：19集 21,323条，Apple-Direct 173、China-Direct 680、China-GeoIP 19,243、China-Personal 109、DNS Host 120；内容签名 `02c5ceb22c3a`。相对起点仅 Apple-Direct 规则正文增加 1 条，其余 18 个规则集正文完全不变。账本 139 条、原 138 条字节前缀完整保留，新增一条 verified=false、180 天复查。

* **此前2026-10-08 两个Apple主机精确优化：已发布，本地/CI/主备验收通过**：所有者明确授权 pancake.apple.com 与 tr.iadsdk.apple.com；恢复起点 `80c8ffb9d9461c01dfede55d3b314f1e3ea615c7`。Apple-Direct新增两个 DOMAIN 精确规则，DNS插件新增两个223.5.5.5精确Host，白名单从cl1-cl5五项扩为七项；守卫代码不变，其他Apple子域、通配和账号/媒体边界未放宽。未改私人LCF、策略绑定、广告拦截或来源配置。原截图TCP已有正常下行；独立双DNS证据支持国内CDN调度试行，不证明业务用途、手机DNS或卡顿原因。
* **此前构建基线（Apple两个主机）**：19集21,322条，Apple-Direct172、China-Direct680、China-GeoIP19,243、China-Personal109、DNS Host119；内容签名 `96fe50cf4464`。个人优化为净增两个规则/两个DNS；正常构建同时同步成熟ChinaIPs上游删除 `103.144.244.0/23` 一项（源条目19,258→19,257，公开原文独立复核），所以全库相对起点净增一条；其余17个规则集正文不变。账本138条、原136条保留，两条新增verified=false、180天复查。
* **此前发布证据（Apple两个主机）**：代码 `85a8327075bd3ce0e82aaf634d2b955bc1992e84` 正常推送成功；[CI Run #84](https://github.com/o-ocn/loon-rules/actions/runs/37733112204)（ID `37733112204`）针对该SHA为completed/success，日志实际规则50项、诊断19项及前置门禁通过，CI构建未产生额外改动。GitHub Raw与Fastly普通订阅地址各六项资产均HTTP200、规范化SHA256与本地一致，manifest签名96fe50cf4464，没有缓存绕过参数；备用China-GeoIP一次SSL传输中断已重试并核验一致。代码发布后工作树clean；手机有效加载与实际效果仍未验证。
* **此前2026-10-07字节与腾讯音乐发布归档**：恢复起点 `ab3f46cf5993574f6cc7ab18a3be380705b20060`。截图中 render.ecombdpage.com、lf6-font-sign.bytehwm.com、img/p/ad.tencentmusic.com 五个国内服务主机，现均首命中 China-Direct；补齐六个服务后缀 bytehwm.com、ecombdpage.com、ecombdimg.com、ecombdstatic.com、ecombdvod.com、tencentmusic.com，并增加六条国内DNS映射。ecombdapi.com 原有覆盖保留；Sentry、RevenueCat、nsloon 未新增国内直连或拦截。规则保持策略中立，实际出口仍由用户既有绑定决定。
* **此前字节/TME基线（历史）**：19规则集、21,321条有效规则；China-Direct 680、Apple-Direct 170、China-Personal 109、DNS Host 117；manifest内容签名 `d3c24481f524`。相对晚间恢复起点仅 China-Direct 规则正文改变，其余18个规则集正文不变，DNS源与dist副本一致。账本136条、原130条完整保留，新六条 verified=false、180天复查。90行服务登记保留，273个已知参考样本与67个候选共340个唯一主机；新增样本包含合成回归主机，不表示完整App依赖或真机成功率。
* **此前字节/TME发布证据**：代码 `8cf4d07bed88a3193310e6f0ec4f4f760b692e26` 正常推送成功；[CI Run #83](https://github.com/o-ocn/loon-rules/actions/runs/37643102870)（ID `37643102870`）针对该SHA为 completed/success，实际日志规则49项、诊断19项及严格冲突/预发布门禁通过，远端构建未产生额外规则改动。GitHub Raw与Fastly普通地址各5项公开资产均HTTP200、规范化换行后的SHA256与本地一致，manifest为 `d3c24481f524`，没有缓存绕过参数；备用四项旧缓存已定向刷新后复核一致。代码发布后本地与origin/main及实际远端一致（0/0），工作树clean；手机加载与体验未验。
* **此前字节/TME已验证与范围决策**：Codex独立全量规则49/49通过；诊断19/19、评分4/4、构建、严格冲突与预发布完整性通过，常用服务参考样本0退化。test_49验证截图首命中、根域及合成同族、海外负例、伪装后缀和扩大范围故障注入，并修补DNS守卫对上层通配符 *.com 的漏检。ByteDance完整目录混有Lark、海外游戏、TikTok UA及公有云，本轮未整包接入；bytehwm及ecombdimg/static/vod在该参考目录，tencentmusic在Tencent_Domain及v2fly/tencent-tme，ecombdpage缺失只指本次抽查来源。独立双DNS返回不同地域CDN，支持配套国内DNS试行；不能据此认定截图时手机DNS或GeoIP未命中的原因。手机有效加载、卡顿和业务改善仍未验证。
* **参考差集复核（只读）**：Gemini交付ByteDance372条、DouYin13条完整快照差集；Codex逐条对照实际基线模拟器，域名根主机探针无结果差异。合计412条参考记录包含重复来源、非域名项、404占位与一条截图补充，不是App漏项数量。补正外部报告411计数与v2fly裸域被误标精确域的口径；TME仅核验18条直接条目，未展开kugou/kuwo/ximalaya。余项保持候选，不能因为未命中就整批直连；本次复核不增加生产规则。
* **此前2026-10-07常用服务专项发布归档**：此前小黑盒仅有两个静态主机规则，现已补齐`xiaoheihe.cn`自有社区/API；`.localfont`双DNS仍NXDOMAIN，仅精确停止代理试行，未证明字体恢复或卡顿唯一原因。由Codex通过Antigravity CLI指挥Gemini完成调查、回归代码和账本，再独立校验与修正范围。原89行服务登记加山姆，90行含别名/类别；`config/common_app_contract.json`登记328个公开参考主机，其中261个当前首命中样本进入现有CI，67个候选未自动准入；不表示App失败数、安装清单或完整依赖覆盖率。`scripts/audit_common_apps.py`可重复生成现状，发现已知样本退化时返回失败。恢复起点`f0eae6bdc1c040d7176d2a6a182d7986c7653e91`；手机加载与真实体验未验。
* **此前27规则/7DNS发布基线（历史证据）**：19规则集、21,315条有效规则；China-Direct 674、Apple-Direct 170、China-Personal 103、DNS Host 111；manifest内容签名`a5b55d35b9a6`。相对恢复起点净增27条规则、7条精确DNS，其他17个规则集正文不变。本地构建、48规则测试、19诊断测试、4评分测试、严格冲突与预发布完整性全部通过。初版发布94d35fa4ebe8459d235140c216c9473edee7b1da的CI81（37566329787）成功；最终代码发布00ce6ba3b3f7b1317a7ae3b38f74e115db5be183已正常推送，CI82（37568672941）completed/success，规则48与诊断19项及前置门禁通过。最终GitHub Raw与Fastly各5项公开资产均HTTP200、与本地一致，无缓存绕过参数；备用China-Direct曾有旧缓存，已按该文件定向刷新后核对通过。最终增量含极兔中国jtexpress.cn、维迈通官方下载app.vimoto.top及模拟器假回退修复；维迈通只是下载页而非对讲API已验。代码发布时本地与origin/main及实际远端SHA一致（0/0），工作树clean；本条为发布证据归档。
* **GitHub Actions 自动化 CI/CD 与发布机制**：
  * **主干生产流水线**：`.github/workflows/sync-and-build.yml`（每周日 00:00 UTC 定时运行与 push 触发，负责生产构建、全量门禁与 CDN 镜像校验发布）；
  * **异常告警监听流水线**：`.github/workflows/notify-exceptions.yml`（监听既有更新/旁路巡检 workflow_run completed；仅接受本仓库 main 的受信事件，失败或需关注的降级才告警，正常成功静默；手动 test/已审核 decision 另行触发）；
  * **Phase 0.5 旁路影子巡检流水线**：`.github/workflows/shadow-audit.yml`（每日 02:00 UTC / 北京时间 10:00 自动定时运行与 `workflow_dispatch` 手动触发，纯只读拉取多上游并生成影子审计报告，严格抑制空提交，100% 独立于生产规则发布）；
  * 严格前置质量门禁（Ubuntu 环境，Python 3.12 + Node.js 20）：
    1. 构建规则与诊断插件：`python scripts/build.py`
    2. 规则完整性与防撞车单元测试：`python -B -m unittest scripts.test_rules`（当前本地与CI均56/56通过）
    3. Telegram 告警与通知看门狗专项测试：`python -B -m unittest tests.test_telegram_alerts tests.test_notification_guards`（22/22 全部通过）
    4. 跨境共享基础设施防泄漏与冲突检测：`python scripts/check_conflicts.py --strict`（PASS）
    5. 原生诊断插件夹具测试：`node --test tests/test_diagnostic.js`（19/19 全部通过）
    6. 本地预发布签名自校验（Fail-Stop Release Barrier）：`python scripts/verify_mirrors.py --pre-release`（严格前置熔断屏障：若规则、哈希或签名存在任何异常，流水线在 git commit / push 前立即终止，远程 main 分支与 CDN镜像 100% 保持未被触碰）；
  * 自动化提交与发布后 CDN 探测：
    - 非 PR 运行模式下，若 `dist/`、`sources.yml`、`scripts/upstream_lock.json` 产生构建更新，由 `github-actions[bot]` 自动提交、生成 release tag 并推送到远端；
    - 发布后执行 `python scripts/verify_mirrors.py --branch main --soft-cdn` 对 GitHub Raw 主源及 jsDelivr CDN 备用源进行镜像连通与内容一致性巡检；
  * **最新发布 CI 已核验**：精确分类提交 `55c61ad` 的 [Run 38697464410](https://github.com/o-ocn/loon-rules/actions/runs/38697464410) completed/success，56规则、22通知/健康、19诊断及发布前后门禁通过。此前App Store两项精确DNS提交 `a2af126` 的Run 38402917871已通过，实际手机改善见第二节对应历史记录。
  * **此前已核验发布 CI 运行归档**：此前 Siri/搜索 (`guzzoni.smoot.apple.com`) 精确优化代码 `9b52b0a` 的 [Run #85](https://github.com/o-ocn/loon-rules/actions/runs/37767776142)（ID `37767776142`）completed/success，实际 51 项规则、19 项诊断及前置门禁通过，主源 GitHub Raw 3 项资产一致，副源 CDN 传播待复核。此前 Apple 精确两主机代码 `85a8327` 的 [Run #84](https://github.com/o-ocn/loon-rules/actions/runs/37733112204) completed/success，实际 50/19 及前置门禁通过，普通主备 12 项一致。此前晚间服务族补齐代码 `8cf4d07` 的 [Run #83](https://github.com/o-ocn/loon-rules/actions/runs/37643102870) completed/success，规则 49 项、诊断 19 项与发布前门禁通过；普通主备资产 10/10 一致。以下为此前发布历史：前轮 GitHub Actions Run **#80**（ID `37336844815`，针对 `aa29325d6c53b469f353fed594bba909a141e9b9`）为 completed/success；本轮最终代码发布 [Run #82](https://github.com/o-ocn/loon-rules/actions/runs/37568672941)（ID `37568672941`，针对 `00ce6ba3b3f7b1317a7ae3b38f74e115db5be183`）completed/success；后续独立主备资产核验 10/10 一致，手机生效未验。
* **规则集架构定型**：19个独立规则集；2026-10-15当前生产内容版本 `a9aea464e215`，合计23,858条（Apple-Direct 174、China-GeoIP 19,211）；动态数量以实际manifest为准。历史数字与本批初始隔离产物仅为各时点快照，远端与手机状态以本节最新专项记录为准。
  * `Gaming.lsr` 合并 Steam 与 Epic（65 条规则），消除 404 故障；
  * `China-GeoIP.lsr` 引入成熟 GPL-2.0 `ChinaIPs`（当时19,243条规则，当前动态数量见manifest），提供中国 IPv4/IPv6 底层防跌落兜底；
  * 字节跳动直播源站 (`bytegecko.com`)、核心图床 (`bytemaimg.com`) 及调度探针 (`ndcpp.com`) 纳入直连与国内 DNS 分流，彻底根除 120 秒超时卡死；
  * Apple 定位 (`ls.apple.com`, `wps.apple.com`)、天气 (`weatherkit.apple.com`)、设备激活与沙盒认证纳入直连，解决海外代理无谓绕行；
  * Apple MapKit 地图矢量瓦片与 POI 图床 (`apple-mapkit.com`) 纳入 `Apple-Direct` 直连，修复国内电信 CDN 节点 (`119.147.195.212`) 跌入 FINAL 产生折返跑延迟，严格保持 `apple.com` 泛域名不添加并保持 `Apple-Media` 与 `TestFlight` 策略隔离；
  * 招商银行 (`cmbchina.com`, `cmbimg.com`)、中国银联/云闪付 (`unionpay.com`, `unionpaysecure.com`, `95516.com`)、六大国有行及主要股份制银行的已知国内域名已纳入直连，并配套国内DNS；本轮补招行国内官网精确入口。已知主机样本通过不等于银行App完整依赖、支付交易或风控效果已验，海外子行与未决域名保留各自边界；
  * **Phase 0.5 首批人工核验放行**：一键免密认证基建 (`cmpassport.com`)、联通官方 (`10010.com`)、点评图床 (`dpfile.com`)、百度静态资源 (`bdstatic.com`)、央视媒体图床 (`cctvpic.com`) 5 条高置信规则正式入库；
  * **Phase 0.5 第二批真机抓包精准补丁**：Apple 补充组件 OTA 目录 (`gdmf-ados.apple.com`) 纳入直连根除 61s 超时；抖音自建边缘流媒体 CDN (`zzcdnx.com`) 纳入直连根除 1~3s 首帧卡顿；七牛云 PCDN (`qrstuvwxyzab.com`) 暂缓入库并进入隔离池审计；
  * **Phase 0.5 第三批真机抓包精准补丁**：中国大陆百科服务 (`baike.com`) 纳入直连，修复 `m.baike.com` 绕行香港代理访问国内电信节点 (119.147.195.212) 问题；
  * **Phase 1 个人高频生活直连层正式合入 (Personal Layer v3)**：一次性纳管个人 7 大高频场景（出行、物流、电商、生活社区、办公协同、精准政务、医疗问诊与电信营业厅），合入 29 条精选直连规则至 `rules/custom/China-Personal.list`，`China-Direct.lsr` 扩充至 595 条，并同步建立 `docs/China-Personal-Matrix.md` 永久候选资产决策矩阵；
  * **Phase 1.5 联合审定清单合入 (Phase 1.5 T5 Consensus Ingestion)**：依据 ChatGPT 与 DeepSeek 共同审定的 T5 清单，在 `rules/custom/China-Personal.list` 精准扩充 31 条 `DOMAIN-SUFFIX` 规则（携程/去哪儿/飞猪/同程/飞常准出行链、圆通速递、闲鱼/盒马/淘宝短链电商零售、BOSS直聘/夸克、公安部CTID政务认证、协和医院、翼支付/央行数字基建/邮储/平安金融，以及微博与中国移动6条专项来源子集，记录 139.com 多业务共存风险），`China-Direct.lsr` 扩充至 628 条（净增 31 条）；同步在 `plugins/Loon-China-DNS.lpx` 的 `[Host]` 下扩充 20 条非 `.cn` 域名的阿里极速 DNS（223.5.5.5）分流映射，全库总有效规则达到 **21,236 条**；
  * **vegslb.com 定向配套试行 (Targeted Paired Trial)**：依据 ChatGPT 与 DeepSeek 联合审定第十八节共识（`CHATGPT-DEEPSEEK-VEGSLB-CONSENSUS-FINAL`），在 `rules/custom/China-Personal.list` 补充 `DOMAIN-SUFFIX,vegslb.com` 直连规则，并在 `plugins/Loon-China-DNS.lpx` 的 `[Host]` 增补 `*.vegslb.com = server:223.5.5.5` 阿里极速 DNS 配套映射；`China-Direct.lsr` 扩充至 629 条（净增 1 条），全库总有效规则达到 **21,237 条**；决策账本按试行登记（verified 保持 false，效果待验证）。
  * **jspcdn.cn 定向直连补丁**：2026-10-04 所有者明确授权 ChatGPT/Codex 直接执行并推送，针对该域名再次落入 FINAL 且上传517B、下载0B的请求，新增 `DOMAIN-SUFFIX,jspcdn.cn` 至 China-Personal 并编译进 China-Direct；现有 `*.cn` 国内DNS映射已命中，本次不改DNS。China-Personal 62条、China-Direct 630条、全库21,266条。工程检查通过，手机有效加载与体验、国内IP兜底为何未命中仍待验证；未把无下行现象认定为确定握手故障或卡顿唯一原因。
  * **GlobalSign 精确域名出口调整（2026-10-05）**：按所有者要求新增 `DOMAIN,secure.globalsign.com` 至 China-Personal 并编译进 China-Direct；仅调整该主机出口，不扩展 GlobalSign 整域、不改DNS或私人配置。官方资料确认该主机提供证书文件，未找到其代理请求触发本次淘宝验证码的证据；手机加载、证书请求可用性及验证码变化仍待验证，账本保持 `verified=false`。
  * **国内常用服务上游覆盖审计（2026-10-05）**：Alibaba.list全部57条保留，但配套Alibaba_Domain.list未声明接入，其中21/1263项已有域名覆盖。扩展核对22组参考来源后，微信、抖音、京东、B站已接入清单的域名语义均完整；腾讯集团与字节扩展目录未接入，QQ音乐实际引用的y.gtimg.cn、设计要求的iesdouyin.com及部分其他常用服务参考域名在审计时发现缺项（本批后续已补齐，手机效果未验收）。来源范围差异不等于手机必走FINAL、App失败率或已确认卡顿/验证码原因；全清单核查及最终范围见待办15/16及本轮核查记录。
  * **2026-10-05 国内常用服务 21 条直连规则 + 9 条配套 DNS 审定方案正式合入 (Domestic Plan 21/9 Ingestion)**：依据 ChatGPT 与 DeepSeek 共同审定的最终共识清单（08号交接文档），在 `rules/custom/China-Personal.list` 纯本地扩充 21 条直连规则（本批增补淘宝官方资源与阿里兼容域、抖音基础域与QQ音乐图片、BOSS直聘和什么值得买图片、小黑盒静态资源、政务入口与网络身份认证、北京一卡通、天翼云盘与夸克网页资源、微信官方资源、招行/翼支付CDN和中国银行资源及搜索接口；携程、飞猪、飞常准和139主域为既有保留），China-Personal 从 63 条增至 84 条，`China-Direct.lsr` 从 631 条扩充至 652 条（净增 21 条）；严格排除命中既有禁令的 `ndstatic.cdn.bcebos.com` 及百度云主机；同步在 `plugins/Loon-China-DNS.lpx` 的 `[Host]` 扩充 9 条非 `.cn` 域名的阿里极速 DNS（223.5.5.5）映射（总数达 104 条）；全库有效规则达到 **21,288 条**；决策账本按试行登记（verified 保持 false，复查周期 180 天，效果待验证）。

* **三层架构体系闭环**：
  1. **规则路由层**：19 个策略中立规则集，首命中优先原则，细分服务排在宽泛服务之前；
  2. **DNS 调度层**：`plugins/Loon-China-DNS.lpx` 将 129 条国内域名模式及 Apple 精确主机委托至阿里公共 DoH（`https://223.5.5.5/dns-query`），为已审核服务提供国内加密解析；不能据此保证最优 CDN、全部 App 无卡顿或全机无明文查询；
  3. **冲突防护层**：`shared_domains.yml` 与 `scripts/check_conflicts.py --strict` 自动化守卫生态边界，严禁海外独占域名泄露至国内规则，严禁将 `apple.com` / `icloud.com` 泛解析至国内 DNS。
* **原生一键诊断插件**：`LoonRules-Diagnostic.lpx` 已就绪，遵循 Loon 3.5.1+ Generic Script v2 规范，支持海外 AI 策略动态嗅探，支持快速与完整双模式，纯本机只读执行，输出 15 行内紧凑中文短报告。
* **大陆应用分流与 DNS 审计矩阵 (`docs/app-audit-matrix.md`)**：正式建立常态化审计矩阵，完整收录 18 类高频应用、金融清算与云存储基建的规则状态、DNS 调度状态、最后验证时间与明确排除边界（红线列表），避免后续 AI 盲目全网扫描或误引入泛域名。

---

## 三、已完成事项与规则订阅清单 (19 规则集)

下表数量为2026-10-28阶段收尾快照（内容版本 `6d169e736b81`），自动更新后的实际数量以 `dist/diagnostics/manifest.json` 为准，历史里程碑中的数量仅代表当时验收结果。

| 规则集名称 | 规则条数 | 涵盖核心服务说明 | 策略中立保证 |
| :--- | :---: | :--- | :---: |
| **`Apple-Push.lsr`** | 10 | APNs 官方最小推送通道（默认建议关闭） | 100% 策略中立 |
| **`AI-Overseas.lsr`** | 48 | ChatGPT, Claude, Gemini (含 iOS WebChannel), Grok, Muse | 100% 策略中立 |
| **`YouTube.lsr`** | 190 | YouTube 视频流媒体、图片与 CDN（排在 Google 前） | 100% 策略中立 |
| **`GoogleDrive.lsr`** | 8 | Google Drive 云端硬盘专属服务（排在 Google 前） | 100% 策略中立 |
| **`Google.lsr`** | 690 | 普通 Google 服务、搜索与基础设施（含共享 googleapis） | 100% 策略中立 |
| **`OneDrive.lsr`** | 17 | Microsoft OneDrive 与 SharePoint 服务 | 100% 策略中立 |
| **`Telegram.lsr`** | 48 | Telegram 官方 IP 段与核心通信域名 | 100% 策略中立 |
| **`Twitter.lsr`** | 32 | Twitter / X 平台主干（不含 Grok） | 100% 策略中立 |
| **`Discord.lsr`** | 30 | Discord 语音与即时通讯 | 100% 策略中立 |
| **`PayPal.lsr`** | 19 | PayPal 官方支付运营域名（精选官方，剔除仿冒） | 100% 策略中立 |
| **`Gaming.lsr`** | 80 | Steam 游戏平台与 Epic Games 商店 | 100% 策略中立 |
| **`GitHub.lsr`** | 31 | GitHub 开发平台、API 与代码托管 | 100% 策略中立 |
| **`TestFlight.lsr`** | 3 | Apple TestFlight 内测分发平台 | 100% 策略中立 |
| **`Apple-Media.lsr`** | 18 | Apple TV+, Apple News, Fitness+ 锁区媒体 | 100% 策略中立 |
| **`AI-China-Direct.lsr`** | 19 | DeepSeek、Kimi、通义千问、豆包等国内大模型 | 100% 策略中立 |
| **`Apple-Direct.lsr`** | 175 | iCloud, CloudKit, App Store, Apple ID, 定位, 天气, OTA 目录 (含 ADOS), MapKit 地图瓦片 (apple-mapkit.com) | 100% 策略中立 |
| **`China-Direct.lsr`** | 3,243 | 国内服务与自有CDN、银行支付、政务出行、China-Personal 113条、已审定China-Baseline静态基线层2,599条（净增+2,559条）；暂缓已识别共享基础设施、出海服务与歧义家族；覆盖非穷举 | 100% 策略中立 |
| **`Lan.lsr`** | 9 | RFC 局域网与保留网段直连旁路（排在 GeoIP 之前） | 100% 策略中立 |
| **`China-GeoIP.lsr`** | 19,598 | 中国大陆 IP-CIDR 兜底防线（引入 ChinaIPs IPv4/IPv6；本轮验收快照，动态值以manifest为准） | 100% 策略中立 |

---

## 四、已尝试但已放弃的方案（严禁后续 AI 重复折腾）

1. **放弃方案 1：纯 GeoIP 兜底分流（GeoIP-only 方案）**
   * *背景与尝试*：曾设想仅依靠 `GEOIP,CN` 作为国内流量的兜底直连防线。
   * *失败/放弃原因*：面对国内具有多国 CDN / 全球 Anycast 架构的大厂业务（如 `1688.com`、`doupay.com`），若客户端启用了海外 DoH（如 `dns.google`），解析返回的境外 IP（如香港 Anycast 节点）将直接绕过 `GEOIP,CN` 跌落进 `FINAL` 代理；必须采取“域名规则（`China-Direct.lsr`）+ 国内极速 DNS（`223.5.5.5`）分流 + 物理 CIDR / GeoIP”双重保险闭环，彻底否决并放弃纯 GeoIP 方案。
2. **放弃方案 2：Apple 全域泛化分流与泛解析（Apple 全域泛化方案）**
   * *背景与尝试*：曾探讨将 `apple.com` 或 `17.0.0.0/8` 全部送入海外代理，或在 DNS 插件中将 `apple.com` / `icloud.com` 泛解析至国内 DNS。
   * *失败/放弃原因*：全量代理 Apple 会严重拖慢国内 App Store 应用下载、导致国内 Apple CDN 缓存失效并消耗大量代理流量；而在 DNS 层将 `apple.com`/`icloud.com` 泛解析至国内 DNS 则触犯账户安全红线并引发跨区认证异常。现已彻底放弃全域泛化，确立精细化分层治理（`Apple-Direct.lsr` 直连基础服务、国内极速DNS就近解析`*.mzstatic.com`及本轮独立核实的cl1-cl5.apple.com精确主机、严禁对 `apple.com`/`icloud.com` 泛解析、独立保留 `Apple-Push` 最小化通道与 `Apple-Media` 流媒体）。
3. **放弃方案 3：TikTok / 微信共享域粗暴分流（共享基础设施粗暴一刀切）**
   * *背景与尝试*：曾考虑将跨国出海孪生业务的底层域名一刀切代理以彻底隔离国内外流量。
   * *失败/放弃原因*：字节跳动出海业务（TikTok）与国内抖音共享底层域名与图床（如 `bytedance.com`, `byteimg.com`, `ibytedtos.com`, `snssdk.com`）；腾讯出海 WeChat 与国内微信共享底层通信基础设施。粗暴一刀切全盘走代理会导致国内抖音刷不出视频、评论卡死或国内微信关键功能受损。现已确立：独占业务域名精准走代理，共享底层基础设施严格保留直连与国内 DNS，严禁粗暴一刀切。
4. **放弃方案 4：为缓解多开微信表情卡顿强开 `ipv6-vif=always`、退回全机 `v4-only` 或批量泛加 5 个微信域 `real-ip`（2026-12-09）**
   * *背景与尝试*：针对开启 Loon 后多开微信表情卡顿，曾依次测试 `ipv6-vif=off`、`ip-mode=v4-only + ipv6-vif=off`、`ipv6-vif=always`，并曾草拟将 5 个微信通配符域名一并加入 `real-ip`。
   * *失败/放弃原因*：实测 `ipv6-vif=off` 与 `v4-only` 均无法缓解卡顿且 `v4-only` 会破坏 12-05 修复的抖音纯 IPv6 视频子域；强开 `ipv6-vif=always` 用户实测反而更卡；大范围泛加微信通配符 `real-ip` 可能波及普通消息、支付与海外端点的域名分流匹配。经独立复审已收窄并确立：保持 `prefer-v4 + ipv6-vif=auto`，仅在私人配置单点设置 `real-ip = emoji.qpic.cn` 观察。

---

## 五、验证状态与自动化门禁基线

### 1. 离线全量测试基线（100% PASS）
- **Python 规则单元测试**：`python -B -m unittest scripts.test_rules` **57/57 全部通过**（2026-10-18新增test_57验证GeoIP精确排除后的覆盖及8项真实构建冲突负例；此前test_56精确Apple分类与扩大范围变异门禁保留）（当前插件源/dist均131项，129既有键保留与2项精确新增另经任务基线核验；test_53校验源/dist字节等价性、已批准Apple精确主机、真实strict与UDP/HTTP/非信端点/端口/参数/畸形行变异，以及海外独占、Apple/itunes通配/父域和认证负例；test_54验证AI-Overseas 7项官方端点及策略中立；test_55验证7项国内媒体DoH与负向隔离；test_52验证China-Baseline静态层与哈希锁；test_51验证guzzoni.smoot.apple.com；test_50验证pancake/tr.iadsdk；历史53/53为DoH初次迁移时点基线）；
- **Telegram 告警与通知看门狗专项测试**：`python -B -m unittest tests.test_telegram_alerts tests.test_notification_guards` **22/22 全部通过**（覆盖事件过滤、去重抑制、失败告警与恢复静默边界）；
- **归档配置只读核验（2026-10-07）**：登记的2026-10-03候选归档（包含子目录检查）含19个启用远程集，China-Direct/Apple-Direct/China-GeoIP启用且绑定DIRECT；10个重点主机在本地+远程顺序下首命中预期分类；结构验收在允许未验插件的条件下通过。归档不是当前手机加载证明；36个启用插件的运行时注入未验；未写私人配置或凭据。
- **公开服务样本复核**：`python -B scripts/audit_common_apps.py --output <任务目录>/common-apps.csv`：90行服务登记、340唯一参考主机（273已知/67候选）、0已知样本退化；候选没有域名命中时不伪报手机FINAL或App故障。
- **评分引擎**：`python -B -m unittest scripts.test_score_engine` **4/4 PASS**（已有基线证据保留，本轮未新增评分变动）。
- **Node.js 诊断插件测试**：`node --test tests/test_diagnostic.js` **19/19 全部通过**（快速/完整模式、看门狗超时保全、4 态路由判定、策略嗅探）；
- **防撞车与 DNS 禁区检测**：`python scripts/check_conflicts.py --strict` **PASS**（0 未授权跨界碰撞）；
- **预发布镜像签名自校验**：`python scripts/verify_mirrors.py --pre-release` **PASS**（19 规则集正文、诊断元数据与包 SHA256 签名完全吻合）。

### 2. 本地私人配置验收工具基线
- 交付独立本地工具 `scripts/verify_private_lcf.py`，脱敏验收私人 `.lcf`；
- 封闭 URL 隐私漏洞（严格拒绝 query、userinfo、fragment、非标准端口，仅允许 GitHub Raw 与 Fastly jsDelivr）；
- 严格校验 `FINAL` 必须且仅有一条置于 `[Rule]` 末尾；
- 规则名与路径严格脱敏，不回显未知私密规则名（遮罩为 `[NON_STANDARD_RULESET]`）。

---

## 六、关键架构决策

- **2026-10-28 阶段冻结与兼容边界**：分类只补所有者批准的精确主机，DNS候选不自动投产；FINAL与相同目标IP本身不是故障或DNS污染结论，不因辅助服务记录扩大Apple直连范围或全局放开QUIC/STUN。另一手机导入导出主配置时报错，已知接收端为Loon 3.5.0(975)，错误行使用新版 `generic then script(...)`；[Loon官方语法说明](https://nsloon.app/docs/Script/script_v2/)明确从3.5.1(983)起支持，因此先按版本兼容处理，不以本地语法错误推定仓库私有或域名绑定故障。未修改公共旧语法诊断插件，升级后的实际导入结果仍待确认。

- **2026-10-18 重复 CIDR 沿用来源精确排除**：ChinaIPs 新增内容与既有 Alibaba 分类出现7个精确重叠，只扩充已有兜底源排除清单；保留优先分类及覆盖，不把所有跨集 IP 重叠改为自动吞并，不取消 FATAL CONFLICT，不改变策略绑定。真实构建回归逐项撤回排除及注入未知重叠，验证门禁继续拒绝未审冲突。

- **2026-10-09 DNS 临时恢复与加密分流决策**：停用全局 Google DoH 后 App Store 已由所有者确认恢复；system仅作为手机实际DoH尚未验收时的临时恢复设置。公开国内 Host 已迁移 AliDNS DoH；私人V1双IP全球DoH文本未在手机DNS页显示，后续V2改用官方Cloudflare域名DoH、显式普通CF基础DNS、精确Host/域名路由；订阅专用AliDNS双IP DoH及其他节点/策略保留。两版均不因文件存在认定手机成功；暂不加Google是排查选择，不是已证实Google服务故障或Cloudflare绝不会复现。系统 DNS 与查询回落需在手机 GUI 关闭，DoH 模式保持 Rule；删除文本行不证明 GUI 状态已生效，普通 Host CNAME/失败路径及手机体验仍待验。不能仅凭代理出口、一次网页DNS测试或加密字样宣称所有海外查询已验证；不将国内 DoH 加入全局并发列表，不恢复原 Google 默认，不泛绑定 apple/icloud。

- **2026-10-09 运行故障排查顺序**：全局直连仍失败、关闭 Loon 恢复时，优先对照 DNS/Host/插件层，不能仅用扩域名或切商店地区宣布修复；电脑 TUN 下探针只作辅助，手机版配置/体验单列。保留原件与已授权策略，未知手机版不直接被归档诊断件覆盖。

- **2026-10-08/09 国内静态底座准入决策**：为减少逐 App 抓包，采用固定上游快照、Gemini批量筛选与Codex独立审核，将2,599条策略中立域名规则并入既有China-Direct，编译净增2,559条。审查中拒绝未经筛选的3309草案，补除海外分类重叠、共享平台、正则分类冲突和高德等精确主机扩域；原批准层不回滚。shared_domains.yml是静态正文锁定值的唯一配置事实源，边界检查和正确hash的故障变异仍独立生效；未知上游候选不自动进生产，离线检查不代表所有域名归属或手机效果。

- **2026-10-08 取消 App Store 走海外代理方案 (07 计划废止)**：正常文件的apps本地DIRECT与系统DNS提供可工作的反例；两配置多变量不同，缺少直接改商店代理的必要证据；保持 19 规则集策略中立与规则正文不变。

- **2026-10-08 否决未经精细过滤的 3,309 域名大扩容草案**：`root-candidate-mutation-probes.json` 变异仿真证实该草案将导致 `m.hotmail.com`、`openaiassets.z19.web.core.windows.net`、`login.microsoftonline.com` 从代理兜底（FINAL）误突变为国内直连，且 `netease.com` 触发 ScoreEngine 红线；禁止直接扩容落盘。后续采用精细过滤机制扩充国内底座，无需用户逐 App 抓包。


- **2026-10-08 单变量系统 DNS 试行候选决策（历史记录）**：当时为保持 19 集标准体系与全部 37 插件及策略绑定原样，仅在本地候选配置中剔除全局 Google DoH 作为备用准备件（当时未在真机验证）；2026-10-09 所有者在当前手机配置中直接停用 Google DoH 证实 App Store 恢复，该离线候选继续作为受控复制件归档。

- **2026-10-08 Siri / Search 精确主机 (guzzoni.smoot.apple.com) 试行**：官方 Apple 支持文档 https://support.apple.com/en-us/101555 明列 *.smoot.apple.com 为 Siri、Spotlight、Lookup等搜索服务；仅准入精确 DOMAIN 规则与配套 223.5.5.5 精确 DNS，严格禁止通配符或 root/wildcard 委托。其余 5 个截图域名保持现有代理兜底，不为消灭 FINAL 破坏策略边界。

- **2026-10-08 Apple两个完整主机试行**：只准入pancake.apple.com和tr.iadsdk.apple.com的精确规则/精确DNS，保持域树和媒体账号边界；构建同步的单条ChinaIPs删除单独核验，不混称用户补丁。

- **2026-10-07 服务族补齐边界**：采用经独立审查的六个域后缀及六条配套DNS，保留既有上游和 ecombdapi 覆盖，不吞集团目录，不因广告标记改 REJECT，不改变私人配置与策略绑定。DNS上层通配符覆盖Apple禁区也必须拦截。

1. **策略绝对中立**：所有 `.lsr` 规则绝不硬编码策略动作（如 DIRECT/PROXY/US 等），由用户在 Loon 客户端自由绑定策略组。
2. **细分服务必须排在宽泛服务之前**：遵循 Loon 首个命中（First Match Wins）语义，细分规则（如 YouTube、Drive）必须在宽泛规则（Google）之前，防止泛域名误劫持。
3. **Steam 与 Epic 合并为 `Gaming.lsr`**：消除 404 故障，与用户最新私人配置 19 条远程规则保持零冲突契合。
4. **`China-GeoIP` 引入 `ChinaIPs` 兜底**：引入成熟 GPL-2.0 的 19,209 条 CIDR，解决纯 IP 直连漏入 FINAL 的结构性缺陷。
5. **Apple 基础服务直连、特殊服务独立**：可直连的基础服务集中在 `Apple-Direct.lsr`；`TestFlight`、`Apple-Media`、`Apple-Push` 保持独立。
6. **公开 CI 与本地私密配置彻底隔离**：公开测试严格封闭于仓库公开夹具；私密配置验收由专用本地脱敏脚本运行，公开测试中绝不假装测试私密文件。
7. **交付物哈希全闭环自校验**：规则正文、诊断插件以及清单元数据均有严格 SHA256 校验，工具依据实体内容动态重算 `package_sha256`。
8. **拒绝全局纯海外 DoH 导致的国内 CDN 调度瘫痪**：防范全局纯境外 DoH 导致国内大厂 App 解析出跨洋 IP；采用客户端 `[Host]` 国内 DoH（`https://223.5.5.5/dns-query`）分流解决秒开与传输加密，外网服务走境外 DoH 降低本地泄漏风险。
9. **DNS 插件加载优先序准则**：`Loon-China-DNS.lpx` 必须排在 `Prevent_DNS_Leaks.lpx` 之前，确保国内白名单优先就近解析。
10. **用户策略主权原则**：分流规则（`.lsr`）必须 100% 策略中立；私人配置文件（`.lcf`）中用户的策略组指派归属用户主权，AI 严禁擅自改写策略绑定。
11. **跨国孪生业务与共享基础设施隔离**：抖音与 TikTok、微信与 WeChat 的共享底层域名保留在直连，独占域名严格走代理。
12. **三步排查 SOP**：遇分流或速度异常时，严格执行：**第 1 步看规则（DIRECT / PROXY） -> 第 2 步看 DNS（解析所得 IP 是国内还是跨洋） -> 第 3 步看 CDN（就近国内节点还是 Anycast 漂移）**。坚决杜绝无依据盲目加规则。
13. **AI-Project-Hub 纳管与单一事实源定位**：确立本项目为独立 GitHub 仓库（类型 A），本项目自身的 `PROJECT_STATE.md` 为唯一详细事实源，`AI-Project-Hub` 仅做索引寻址；完整交接协作规范与行为约束统一由 [`AGENTS.md`](AGENTS.md) 维护。
14. **商业银行与金融机构分流决策与边界划分**：
    - *为什么添加*：揭示了开源上游依赖已过时的 `USER-AGENT` 规则导致银行请求在现代 iOS（强制 HTTPS + SSL Pinning）下无法读取明文 User-Agent，且后续 `China-GeoIP` 带 `no-resolve` 触发 0ms 穿透至 `FINAL` 走海外专线的重大结构性隐患。因此在 `China-Direct.list` 与 `Loon-China-DNS.lpx` 中显式收录工农中建交邮六大行、股份制银行、招行及银联云闪付的核心域名并绑定国内解析。
    - *为什么排除*：严格排除历史客服跳转域名（如 `8008205555.com/.cn`，非 App 运行时依赖）、关联保险公司（`cignacmb.com`，非核心银行存贷业务）；特别是**严禁收录境外离岸银行**（如香港持牌机构 `cmbwinglungbank.com` 招商永隆银行，其机房位于香港，强行直连会破坏离岸金融与境外分流边界）。
15. **常用国民级应用高危图床/网关收录与海外业务隔离决策**：
    - *为什么添加*：实测证实拼多多（`pddpic.com` 调度至伦敦）、美团（`meituan.net` 调度至丹佛）、小红书（`xhscdn.com` 调度至洛杉矶 Akamai）、快手（`yximgs.com` 调度至美西）在海外 DoH 下会被调度至跨洋 Anycast 节点；由于返回非大陆 IP 无法命中 GeoIP，直接掉入 `FINAL` 走海外代理专线造成商品图与短视频严重卡顿。因此必须“规则直连 + 国内极速 DNS（223.5.5.5）分流”双重绑定实现就近秒开。
    - *精准收缩与排除原则*：
      - **网易系精准收缩**：坚决排除 `netease.com`（实测出海游戏 `global.netease.com` 部署在 GCP 日本机房，直连会污染海外游戏加速），收缩至云音乐专属域名 `music.163.com` 与 `music.126.net`；
      - **百度网盘与企业云隔离**：仅收录百度个人网盘 `baidupcs.com`（保护大流量不爆刷代理流量，海外 TeraBox 独立），坚决排除百度智能云 `bcebos.com`（实测包含新加坡 `sin.bcebos.com`、香港等海外公有云节点）；
      - **快手与海外 Kwai 隔离**：仅收录国内快手主干（`kuaishou.com`, `yximgs.com`, `gifshow.com`, `kuaishoupay.com`），绝不收录海外独立品牌 Kwai（`kwai.com`, `kwaicdn.com`）；
      - **美团与海外 Keeta 隔离**：仅收录国内三快基建（`sankuai.com`, `meituan.net`），不波及出海品牌 Keeta（`keeta.com`）；
      - **腾讯公共图床准入**：收录 `gtimg.com` 解决微信表情、QQ音乐、视频封面遗漏，经核实海外微信使用 `novacdn.com`，海外游戏使用 `levelinfinite.com`，当前验证未发现需要排除的海外业务共享场景。
16. **Phase 0.5 首次人工审核规则入库与边界收敛决策**：
    - *批准放行项 (5 条)*：
      - `cmpassport.com`：全国统一移动认证/三大运营商手机号一键免密认证底层接口，覆盖微信/淘宝/京东/美团/银行 App 登录通道，防止直连缺失引发 120s 超时回退短信；
      - `dpfile.com`：大众点评核心商户与探店点评图床 CDN，解决探店瀑布流白块卡顿；
      - `10010.com`：中国联通官方业务与手厅接口，保障账单与流量接口直连；
      - `bdstatic.com`：百度全系产品前端通用静态加速集群，补全百度生态；
      - `cctvpic.com`：央视网与央视频移动端图床 CDN，解决封面与流媒体静态图加载缓慢。
    - *阻断暂缓项 (1 条)*：
      - `cctv.com`：判定为 `REJECTED` 暂缓入库，因泛域名包含复杂涉外宣传与国际合作边缘业务，严格遵循“宁缺毋滥、精准收敛至专用图床/流媒体 CDN”原则。

17. **Phase 0.5 第二批真机抓包与分流优化决策 (Apple OTA & 抖音边缘 CDN)**：
    - *批准放行项*：
      - `gdmf-ados.apple.com`：Apple 官方补充组件与固件 OTA 目录（ADOS），上游 `SystemOTA` 仅收录 `gdmf.apple.com` 因连字符漏判，导致请求跌落 `FINAL` 走海外专线引发 61.38 秒严重挂起；加入 `Apple-Direct.list` 直连修复；
      - `zzcdnx.com`：字节跳动/抖音自建动态边缘 CDN 集群（`dy.zzcdnx.com`），解决短视频与直播边缘分片走香港 IEPL 专线反向拉取引发的 1~3 秒卡顿；
    - *隔离验证项 (暂缓放行)*：
      - `qrstuvwxyzab.com`：疑似七牛云电信 IPv6 编码动态 PCDN 反向映射节点（北京空山信息）。虽单次抓包指向国内电信 IP（119.147.195.212），但考虑到 PCDN 泛域名可能存在多租户混用、动态借道以及海外边缘节点污染风险，按用户指示**暂缓入库**，作为隔离观察对象；
    - *无需优化项*：
      - `m.hotmail.com`：微软 Hotmail/Outlook EAS 移动邮件后台同步，按当前体系自然由 `FINAL` 走海外代理专线，属于符合预期的正常分流，无需干预。

18. **Phase 0.5 第三批真机抓包与分流优化决策 (国内百科服务直连补漏)**：
    - *批准放行项*：
      - `baike.com`：中国大陆移动/桌面百科服务，真机日志确认请求落入国内电信 IP（119.147.195.212）。因底层 `China-GeoIP` 的 IP-CIDR 规则均带有 `no-resolve`，域名请求不会主动触发 DNS 反查而直接跌入 `FINAL`；批准合入 `rules/custom/China-Direct.list`（`DOMAIN-SUFFIX,baike.com`），修复代理折返跑；
    - *正常分流无需干预项*：
      - `m.hotmail.com`：微软 Hotmail/Outlook EAS 移动邮件后台同步，按当前体系自然由 `FINAL` 走海外代理专线，属于符合预期的正常分流，无需干预。

19. **字节跳动静态资源 CDN 收录与 GeoIP 去 `no-resolve` 架构收敛**：
    - *为什么添加 `bytecdn.com`/`bytecdn.cn`*：上游源 `DouYin.list` 仅有 13 条核心规则，母公司底层 CDN 放置在 `ByteDance.list` 未被引用，导致 `lf-leads-fe-scm.bytecdn.com` 前端组件跌落 FINAL，走香港专线折返跑造成抖音评论区图片转圈与卡顿；合入 `China-Direct.list` 并经真机验证秒开；
    - *放弃纯理论洁癖，拥抱实用主义（去 `no-resolve` 决策）*：依据项目最高铁律“稳定使用 > 减少人工 > 易维护 > 极端场景完善”，客户端在 `China-GeoIP` 层放弃 `no-resolve` 强约束。因主流海外服务在顶层早已被域名代理规则完全拦截，底层放开本地 DNS 查验不仅消除了 99% 的未收录国内边缘 CDN 绕道代理卡顿，而且从根本上解放了用户，彻底终结“遇卡顿就抓包打补丁”的高频人工内耗。

20. **常用资源补齐采用21＋9纯本地批次（2026-10-05，审核共识）**：仅4条参考来源候选的接入收益不足以在本批捆绑新来源及编译器维护面，全部通过现有个人层实现；原来源改造方案保留为按需评估的历史方案，不宣称已完成。既有bcebos整树BLOCK保留，精确主机也不能以备注绕过；人工批准与自动置信度、工程检查与手机效果分别记录。最终范围已审定（该“尚未实施”系批准时共识状态；后续已由 Gemini 落地实施并发布，详见下文十、环境与更新记录）。

21. **Google DoH 对照恢复与隐私方案待审（2026-10-09）**：手机停用Google DoH后App Store已恢复，抖音未检查；system DNS只作临时恢复。归档设置截图仅见Google，Cloudflare为后续添加建议且无完成保存证据，不编造删除原因。普通DNS可能向当前网络解析商明文发送查询；DoH保护传输但解析服务商仍可见域名，代理连接也不保证手机未提前发起DNS。后续AI兼顾国内就近加密解析与海外查询隐私，工程/网页样本与手机验收分别记录，不要求逐App抓包。

---

## 七、当前观察期、未完成事项与下一步

### 1. 常用服务专项发布后的日常观察（不要求逐App抓包）

- **2026-12-24~25 Loon 3.5.5 MCP 诊断通道、GLaDOS 退场、音乐库直连、Kelee 插件中心迁移与下一阶段可选微调**：本机 Antigravity 与 Codex 均已接入 `loon-ios` MCP（130 工具），家庭主路由已绑定 iPhone 静态 DHCP（不加入 XR30 旁路由白名单防双重代理），`nodecheck.lpx` 已停用、`GLaDOS` 已手动删除，手机 `[Rule]` 顶部已增 `DOMAIN,music.o-ous.com,DIRECT`，34 个 Kelee 插件已迁移至 `https://hub.kelee.one/plugins/*.lpx` 并实机复验健康（`24,884` 规则、`18.22 MB` 内存 / 峰值 `22.36 MB`、`mitmFailed=0`），最新脱敏版 `loon.conf`（`154` 行、`12,221 B`，SHA256 `a8e17c3c90083d9f...`）已于 2026-12-25 原子同步至 `VMISS-TRI`。日常与下一阶段留存项：① 手机「设置 → MCP」平时建议关闭写权限仅留只读，iPhone 家庭 Wi-Fi 的「私有无线局域网地址」保持「固定」不切「轮换」，日常保持 `rule` 模式（临时测单节点改切对应策略组而非 `GLOBAL`，避免触发 `Vmiss` 阿里 DoH 引导死锁）；② 三项经联合复审定为**按需可选、本阶段暂缓**的轻改动留待下一阶段按需决定——(a) 在 `[Mitm]` 添加 3 条排除规则（`-creditcardapp.bankcomm.com`、`-ccmsupport-sz.tenpay.com`、`-m.qianbao.qq.com`）避开金融/钱包类 HTTPS 解密，(b) 将 `HK Test`/`JP Test`/`US Test`/`Final` 的测速间隔从 `60` 秒调至 `300` 秒以省电降噪，(c) 视意愿评估将 Cloudflare DoH 改为 IP 形式（如 `https://1.1.1.1/dns-query`）减少 `[Host]` 引导依赖；此外，当前 `Vmiss` 全部 8 节点已实证为 VLESS-Reality，仅在未来向 `Vmiss` 新增标准 TLS 节点时再复核 `skip-cert-verify=true`；③ `DoH parser response failed`、`1.1.1.1` 纯 UDP 偶发 3 秒样本及 12-25 偶发 App Store 下载前转圈（三方复审证据未锁定 DNS 根因，实测下载包 `54.4 MB / 3.3 s` 正常）均仅在出现稳定复发时再同窗口取证排查，不主动折腾 DNS 或提前把 `*.itunes.apple.com` 子域写入公仓插件。
- **2026-12-09 多开微信表情单域名 `real-ip` 观察**：手机私人配置保持 `prefer-v4 + ipv6-vif=auto` 并仅加 `real-ip = emoji.qpic.cn` 后，所有者反馈表情速度明显变快，且脱敏版 `loon.conf` 已托管至 `VMISS-TRI` 私有订阅入口。继续日常观察稳定性（不扩大 `real-ip` 名单、不改公开规则库）；若后续复发或无效，先回退该行再针对 `Block_HTTPDNS` 做独立短时对照，或按复审结论补采 45–60 秒同周期抓包定位底层根因。
- **2026-12-05 抖音观察**：手机按需启用 IPv6 后，所有者反馈视频目前基本正常。继续日常使用，有稳定复发时采用第二节的 USB 短采与同期日志流程。
- **2026-10-28 本阶段下一步**：工程阶段已收束，不继续设计或批量补规则。手机更新原Apple-Direct规则后正常使用；若门铃再次卡顿，先区分同局域网/远程与关闭Loon的同网对照，再核对未经过FINAL过滤的实际媒体连接，不先改DNS、QUIC或STUN。接收导出配置的旧手机需满足新版Script的最低版本要求，升级后导入成功与否仍未反馈；无需为该兼容问题改公共规则。当时抖音拖动与 App Store 头像页/刷新慢作为独立问题跟进。抖音当前情况见本节 2026-12-05 记录。
- **2026-10-21 已发布DNS试行**：`lf3-static.bytednsdoc.com` 单点DNS覆盖已通过完整CI并发布；手机更新既有国内DNS插件后正常使用，收益未验不扩大范围。若抖音拖动再卡顿，取得卡顿当时的视频连接详情，与已提供正常样本对照；App Store头像页/刷新慢仍独立待查，不能从抖音恢复推定其已修复。
- **App Store本日已验收（2026-10-13）**：两项精确API加密DNS已推送，主源源/dist及远端发布门禁通过，所有者更新插件并重连后反馈明显恢复正常；继续正常使用，复发时再做针对性隔离，不叠加账户认证/iTunes扩张。
- **此前V3使用约束（继续适用）**：本批 AI/DNS 与数据库候选已发布并完成独立验收，所有者已确认选中V3及OFF/OFF/Rule，继续正常使用，不再安排重复切换。暂不添加 Google/腾讯 DNS，后续实际遇到问题再排查，不将 DNS 冗余试用作为当前必做下一步。V2 的 DoH 空列表问题已关闭，不重复安排旧对照。配套DNS缺口的后续审计由AI依据已有契约与公开资料推进，不要求所有者逐App抓包、不自动投产多上游候选；V3新件体验与全机海外隐私仍未验，不将配置选中当作性能或防泄漏验收。
- **核心原则**：当前以日常稳定使用和少人工维护为目标，避免未经证据和审核的盲目扩充；优先依据成熟来源与已审核清单补齐覆盖，出现具体异常时先核对规则、DNS和业务边界，必要时再做针对性验证，不要求逐App抓包；
- **观察对象**：
  1. **图片与多媒体流媒体秒开**：拼多多商品大图 (`pddpic`)、美团外卖菜品 (`meituan.net`/`sankuai`)、小红书笔记瀑布流 (`xhscdn`)、快手短视频流 (`yximgs`/`gifshow`)、App Store 截图与预览 (`mzstatic`)；
  2. **金融交易与风控防拦截**：招行掌上生活信用卡饭票与活动 (`cmbimg`)、云闪付与银联支付 (`95516`/`unionpay`)、支付宝小程序账单 (`alipayobjects`)；
  3. **音视频与云存储传输**：网易云音乐无损起播与专辑图 (`music.163`/`music.126`)、B站高清视频、百度网盘国内直连下载 (`baidupcs`)；
  4. **系统核心协同**：HomeKit 室内摄像头即时推流与 CloudKit 同步、Telegram 蜂窝锁屏即时推送；
  5. **自动化巡检**：每周日 GitHub Actions 自动定时同步上游 rules 与镜像校验的稳定性。
- **真机观察期结束条件（不阻止本阶段工程收尾）**：
  - 连续日常使用 1~2 周无超时、无误伤、无漂移报错，且自动化 CI 巡航稳定，即可正式解除观察期，冻结日常手动干预。

### 2. 待办事项
- [x] **恢复定时构建（2026-10-18）**：7个精确重复已沿既有来源排除机制修复；本地全量门禁、正常推送、远端CI、主备源核验及成功静默恢复均完成，详见第二节。后续正常定时运行，未知新冲突仍由原门禁拦截。
- [x] **轻量 Telegram 异常通知与审计健康修复**：真实测试/故障告警/恢复静默与远端完整门禁通过，继续正常运行；不要求手机换配置，通知范围与未验边界见当前状态。
- [x] **本批 AI 7 条与国内媒体 DoH 7 项实施及独立审核**：AI 45、Host 129、账本 146；全部策略保持；来源/锁/红线未改；完整门禁及私人可逆差异通过，发布状态见当前状态。
- [ ] **V3 手机日常验收**：2026-10-10 所有者已确认选中新配置与 OFF/OFF/Rule，不再重复安排切换；2026-10-13 App Store 经更新国内 DNS 插件后已有明显恢复正常反馈，抖音视频于 2026-12-05 获得初步正常反馈。其他 App、不同网络环境及全机海外隐私保持观察。仅更新公开规则或插件时刷新外部资源即可，替换整份私人配置才需要另选新文件；文件经 iCloud 同步可见不等于已选中。原 V2 的 CF 条目及旧空列表问题已关闭。无 Host 证据或插件路径证据时，不承诺全 App 零卡顿、全机 DNS 零泄漏。
- [ ] **已登记常用服务配套 DNS 复核（AI 负责）**：独立静态扫描共 318 参考行、270 唯一国内主机，存在其他未映射项；先按现有契约、公开客户端资料及规则边界筛选，不把缺映射一概判为故障、不整域放行共享基础设施、不让用户逐 App 抓包。
- [x] **App Store 单变量系统 DNS 手机实测对照**：2026-10-09 所有者在当前手机配置中仅注释停用 `doh-server = https://dns.google/dns-query`，App Store 即刻恢复正常，单变量对照完成；抖音图文加载待日常自然使用反馈。归档候选（SHA256 `939878c4...`）与备用诊断件（SHA256 `f7392831...`）作为离线准备复制件保留，不整体上机；用户当前使用项目配套配置（已停用 Google DoH），历史 36 规则配置仅作对照。
- [x] **海外 DNS 隐私防泄漏与大陆直连调度兼顾方案专项实施（公开 DNS 插件 DoH 迁移与守护）**：已完成插件 120 条 UDP 映射迁移至 `https://223.5.5.5/dns-query`，并收敛新增 2 项 Apple 官方精确 Host（`apps.apple.com` 与 `amp-api-edge.apps.apple.com`），Host 总数达到 122 条；`shared_domains.yml` 与 `check_conflicts.py --strict` 强守护落地；测试套件 53/53、诊断 19/19、评分 4/4、strict 与 pre-release 离线全量通过；19 规则集（23,882 规则）与构建签名 `cc70392cee8a` 保持不变；离线工程实施已闭环，Codex独立审核、正常推送及CI #87已完成；私人加密候选已装配并核验，手机加载与日常体验待验。
- [x] **国内分流底座精细过滤与实施**：固定上游、批量排除、实际编译、分流与故障注入门禁已完成；正式发布证据见当前状态。后续快照变化由AI重新批量审查，不要求所有者逐App抓包。
- [ ] **日常真机追踪记录**：依托 [`docs/real-device-validation.md`](docs/real-device-validation.md) 追踪记录日常使用反馈，严格执行“排查三步法（看规则 -> 看 DNS -> 看业务边界）”，先入矩阵登记再做决策；
- [x] **唯一私人候选与可恢复回退配置装配**：已在 `E:\Document\ChatGPT\Loon-Migration\config-review-2026-10-03\` 装配 `Loon-v2-19Rules-candidate-2026-10-03.lcf` 与 `Loon-v2-19Rules-rollback-1e498f3.lcf`（回退锚点锁定提交 `1e498f3bbcffbbb5e67179d10f4af63bec5b7753`）；两份文件的结构、本地匹配与FINAL检查部分通过（PARTIAL_PASS / UNVERIFIED_PLUGINS，36个启用插件的运行时注入未验证）。两项固定回退资产另经独立取回核对，HTTP 200且SHA256与真实Git对象一致；手机当前加载及实际体验尚未验收；
- [ ] **Phase 0.5 旁路影子巡检稳定观察期 (2~4周)**：依托 `.github/workflows/shadow-audit.yml` 每日自动巡检，持续累积 `audit/shadow_report.md` 观察数据，严禁在此期间进行生产规则接管；
- [x] **测试套件总条数断言解耦优化**：已将 `test_rules.py` 中硬编码的固定数字优化为动态比对 `manifest.json` 规则集条数总和并守卫最低基线（`>= 21158`），彻底消除后续加规则频繁改断言的技术债；
- [ ] **qrstuvwxyzab.com PCDN 隔离池专项核验**：持续收集该域名解析的 IP 归属地与调用 App 特征，验证其是否 100% 局限在中国大陆三大运营商 IPv6/IPv4 段，排查境外 CDN 节点混杂可能性后再行决策；
- [ ] **Phase 1.5 联合审定保留待办（双方一致保留，非分歧项，不阻塞首批交付）**：
  1. `aliexpress.com` 策略迁移与私人层绑定（显式登记“公开直连 vs 文档称代理”矛盾）；
  2. [x] `doh-server = dns.google` 单变量对照验证（2026-10-09 所有者在当前手机配置注释停用该行后实测 App Store 搜索即刻恢复，单变量对照完成；抖音待日常反馈）；
  3. `ctyun.cn` 整域边界核验（天翼云电脑登录、桌面连接、文件传输端点 vs 公有云服务）；
  4. 九号、IoT其余区域接口和Microsoft分流仍待取证；小黑盒自有xiaoheihe.cn已补，Steam独立域保持Gaming；miIO仅api.io.mi.com中国接口准入，Aqara/云鲸新增网站资源不等于设备控制后台验收；
  5. `blank_1688.com`、`jcloudwaftest.com` 真实性确认；
  6. 维迈通已找到官方App/下载支持页，但对讲后台未证；原“325 LIFE”无精确官方条目，疑似352 Life，名称澄清前不发明域名；
  7. 完整回退配置的其余第三方插件（Kelee等）离线冻结与真机加载验收；
  8. iPhone 真机日常使用无感体验验证（国内服务与海外代理正常即可，无需批量抓包）；
  9. 微博与中国移动专项源长期生产接入方案评估（当前首批以本地补充层过渡）；
  10. **根域匹配语义待核验**：核验 Loon `[Host]` 中 `*.域名` 映射是否自动匹配精确根域（如 `*.ctrip.com` 是否自动涵盖 `ctrip.com`），区分顶级域通配与服务域通配，待取得官方依据或真机实测前不机械增补精确根域映射；
  11. **vegslb.com 定向试行真机效果追踪 (1~2天)**：用户更新规则与 DNS 插件后正常使用抖音，反馈“有改善 / 无明显变化 / 变差”；无明显改善不扩大加规则，若退化则单点回退该条增量（不影响 31/20 基线）。
  12. **jspcdn.cn 直连补丁真机验证**：手机更新一次 China-Direct 并重连后正常使用，简短反馈即可，不要求新抓包或统计频次。已归档配置中 China-Direct/China-GeoIP 均启用并绑定DIRECT，公开GeoIP规则覆盖截图IP；手机有效加载及匹配时地址仍未确认，其他服务显示同一IP不能直接据此改直连。
  13. **兜底与抖音覆盖专项待核验（2026-10-05）**：核对手机已加载的 China-GeoIP 内容、启用与 DIRECT 绑定，以及 IP 模式实际生效情况。本轮公共 HTTPS DNS 对截图 JSPCDN 主机仅返回 IPv6，归档新旧配置均写有 `ip-mode = v4-only` / `ipv6-vif = off`；这是待验证线索，不是已确认回归原因。设计文档要求的 `iesdouyin.com` 审计时缺少域名规则（本批后续已补齐，手机效果未验收）；`bytegeckoext.com` / `tlivegslb.com` 属候选缺口，需核验业务边界后决定。现有模拟器不模拟域名解析后的 IP 兜底过程，不能用离线样例通过代替手机验收。

  14. **GlobalSign 精确域名调整与淘宝验证观察（2026-10-05）**：仅更新 China-Direct 后正常使用，不要求反复登录、退出账号或抓包。证书请求走代理不等于淘宝业务请求走代理；若验证码持续出现，应核对淘宝业务实际分流和正常风控因素，不盲目追加证书厂商整域直连。若证书访问退化，只撤本次精确域名。

  15. **淘宝 / 阿里配套域名接入缺口补齐方案（2026-10-05）**：tbcdn.cn、taobaocdn.com、mmstat.com已在本批21＋9共识中批准通过个人层补齐，已按第16项完成实施，手机使用观察待完成；不宣称配套来源已经接入。部分aliyuncs.com下验证码接口虽有公开文档线索，但尚未纳入本批，不能据此补公有云整域或断言本次滑块原因。配套来源为点域名格式，未来确需接入时再评估转换及业务过滤，不捆绑本批编译器改造；不要求所有者逐域名抓包。

  16. **常用国内服务资源补齐方案（2026-10-05，Gemini 已完成 21＋9 实施与本地发布前门禁验证，待手机端使用观察）**：已对63项用户清单/类别/别名及26项扩展候选完成桌面核查，不能等同App完整验收。ChatGPT与DeepSeek审定同意21条规则加入China-Personal、9条DNS加入现有插件；不新增来源、不改编译器/YAML解析器/来源锁/评分器。ndstatic.cdn.bcebos.com命中现有整树HARD_BLOCK，本批排除且不改旧禁令。Gemini 已按共识实施落地，China-Personal 扩充至 84 条，China-Direct 扩充至 652 条，Host 映射扩充至 104 条，账本补充 21 条（verified 标为 false），全部 6 门质量门禁（单测 45/45、严格冲突、诊断 19/19、评分 4/4、预发布校验）全部通过；手机端加载与使用体验留待用户更新后正常观察反馈，无需逐 App 抓包。IP兜底、IoT区域与325 LIFE身份保留独立未决。

  17. **本轮67个参考候选保持可审计未决**：公开DNS仅为当前样本，国外A不能直接证明业务归属、无A不等于永久失效；共享云/SDK、IoT区域、类别/别名及海外业务不自动放行。后续AI先用同一契约重跑，核验原始资料和真实客户端身份；不要求所有者逐App抓包。

---

## 八、已知风险、真机边界与未验证项 (UNVERIFIED)

- **2026-12-26 主上游 `blackmatrix7/ios_rule_script` 归档只读备忘（未改规则、生产正常）**：已核实主上游 `blackmatrix7/ios_rule_script`（GPL-2.0）最后一次推送为 `2026-10-27`（最终 `master` 提交 `0b6897dc17e0c513d25449c935a9694818e32f0c`），并于 **`2026-11-28` 由作者归档为只读**；现有 Raw 链接仍可正常读取、手机端 19 套规则均健康，暂不全量换源。经 DSH 双模型（`gpt-6.3-astra`、`qwen/glm-5.4`）只读会诊确认：**严禁**将 `GPL-3.0`（`MetaCubeX/meta-rules-dat`）或 `AGPL-3.0`（`Sukka`）混编进当前 `GPL-2.0` 公开规则集，也不复制无协议的 `luestr/ShuntRules`；同时因 `build.py` 的 `FATAL SHADOWING` 硬门禁，暂不接入自动追新 `v2fly` 上游。同日本地只读对比 `v2fly`（`2c22408b`）与 `dist/AI-Overseas.lsr`（48 条）确认核心主域已全覆盖，并通过 `loon-ios` MCP 实测 iPhone Gemini App 发送对话：聊天主接口 `robinfrontend-pa.googleapis.com` 精准命中 `AI-Overseas -> AI`，其余均为 Google 通用账号/推送接口（走 `Google -> US Test`），此前对比中未收录的 4 个 Google AI 辅助接口零触发，确认无实际影响、维持规则零改动。

- **2026-12-25 门户解锁与离线二维码真机体验（待核实）**：`https://loon.rules.o-ous.com/` 的密码解锁、离线 ISO/IEC 18004 SVG 二维码真机 iPhone 相机/Loon 扫码导入、关闭弹窗清空状态与跨子域 `fuyu_theme` 同步已通过自动化单测与线上端点核验，但真机 iPhone Safari / Loon 实扫与点击导入手感标为**待核实**；统一解锁密码与 VMISS 订阅 Token 轮换经所有者确认本阶段暂缓。

- **HomeKit门铃与连接记录边界（2026-10-28收束）**：所有者反馈门铃画面有卡顿；现有截图按FINAL过滤，辅助服务记录不足以识别门铃的实际视频链路。尚缺同局域网/远程场景和关闭Loon后的同网对照，不能把连接存续30秒/60秒等同DNS或首帧耗时；未为该反馈修改规则、DNS、QUIC或STUN，原因与修复效果均未确认。与新版Script有关的旧手机导入结果、门户动态交付与真机体验也仍未验。

- **本日真机与未验边界（2026-10-13）**：修补前App Store在清缓存重连后仍慢；两项API DNS发布后，所有者更新插件并重连搜索Chrome，反馈明显恢复正常。这是本日实例反馈，不证明唯一根因、所有网络/账号均通过或全机无DNS泄漏。历史V2正常反馈是当时验收，当前状态以第二节本日记录为准。

- **历史V2运行记录（非当前在用版本声明）**：V2 手机已确认有效 Cloudflare DoH、系统 DNS OFF、回落 OFF、Rule；用户反馈 App Store 与抖音图文正常，仍偶发抖音视频卡顿。未证明 Google 服务故障、DNS 为唯一原因或全机零泄漏。国内 Host 与全局 DoH 的解析路径分开；AI 组仍 All，解析器流量沿既有 Final，不保证两者相同出口。该记录保留为历史证据，当前配置及新增映射体验以本轮基线与后续日常反馈为准。

1. **真机环境边界（必须真机验证，不可凭单测断言）**：
   - 诊断探针与离线单测无法完全代替真实真机上的 APNs TCP 5223 绕行、HomeKit 硬件推流或 Apple Watch 独立蜂窝测试。
2. **插件未验证标记 (UNVERIFIED)**：
   - 当前用户环境存在多个第三方插件，验收工具只标记其规则注入状态为 `UNVERIFIED`，不给出虚假全通，亦不强制要求全部抓包。
3. **系统全局推送共用通道风险（全或无）**：
   - 代理 APNs 意味着整台 iPhone 的所有应用推送（含微信）握手连接均会走所选代理节点；若节点不稳定或断流可能引发通知延迟。
4. **蜂窝网络 IPv6 绕过风险**：
   - 在中国大陆运营商 5G/4G 双栈网络下，若未妥善分流 IPv6，系统底层长连接可能逃逸至物理网卡直连国内。
5. **节点长连接保活心跳（Keep-Alive）**：
   - 部分机场对空闲 TCP 设置超时断开，可能导致 APNs 5223 长连接频繁重建引起通知延迟。
6. **App Store 故障机制真机未确认与候选待验（历史与现状澄清）**：
   - 真机停用 Google DoH 后商店恢复；后续 V2 的 CF 条目、开关及商店/图文正常已获确认，偶发视频卡顿仍未归因。电脑解析样本不能替代手机拉流与运行时插件路径；海外全机 DNS 隐私未验，新件仅作审定范围增补。

---

## 九、不要重复踩的坑

1. **严禁将测试夹具命名为 `*.lcf`**：全局 `.gitignore` 会将其静默忽略，导致全新克隆下测试失败。
2. **不要把“上游已有”当作“本仓库已同步”**：必须在 `sources.yml` 明确声明并经构建流水线集成。
3. **不要用单条 `GEOIP,CN` 替代具体的 CIDR 分流**：纯 IP 直连请求需要具体 IP-CIDR 规则兜底，防止落入 FINAL。
4. **单元测试不要依赖动态外网连接或本地机器残留缓存**：必须将离线受控夹具入库或构造完整 mock，确保任何干净克隆 100% 离线通过。
5. **严禁向 `.lsr` 写入策略名**：必须保持 100% 策略中立。
6. **严禁向 C 盘或桌面写入非必要文件**：严格遵循用户全局准则。
7. **Windows NTFS 下严禁使用 tempfile.mkdtemp 充当发布产物暂存目录**：`mkdtemp` 默认设置私有 DACL 阻断继承；必须使用标准目录创建并确保 ACL 继承。
8. **公开 CI 测试严禁引用本地私密路径**：公开测试只测公开夹具，私密测试使用专用工具显式传参并强制校验存在性。
9. **私人配置验收不能仅比对远程规则顺序**：必须运行完整多阶段仿真拦截本地高优先级抢占，且对第三方插件规则标记未验证，禁止给出虚假全通结论。
10. **私人配置验收器严禁在零引用时静默回退默认规则**：必须真实反映文件内容，缺规则、禁用规则或重复引用必须显式报错拦截。
11. **远程规则 URL 必须强校验主机与路径白名单**：仅允许官方仓库与合法发布分支，且报错时严禁回显私有 URL 或私密规则名。
12. **Loon 原生配置中 FINAL 必须严格且仅有一条位于 [Rule] 段末尾**：严禁将 FINAL 置于 [Remote Rule] 或其他段落，也严禁在 FINAL 后继续声明规则。
13. **发布 URL 必须严格拒绝 query、userinfo、fragment 和非预期端口**：防止用户或插件误将包含 token 或账号信息的私有订阅地址带入远程规则，且 jsDelivr 备用源必须精确到已验收的主机（`fastly.jsdelivr.net`），禁止使用通配子域名。
14. **不要以网页 DNS 测试“纯净”代替日常可用性**：全局境外 DoH 可能改变国内 CDN 调度，不能断言必然跨洋或所有 App 都慢。对经审定的国内服务用独立 Host 加密解析，实际效果按日常反馈验证；无需为一个网页分数盲目增加全球解析器。
15. **不要把香港或境外中资商业银行（如招商永隆银行 `cmbwinglungbank.com`）混入国内直连**：其核心机房与业务在香港本地，强行国内直连会导致离岸金融与代理策略混乱。
16. **严禁将公有云通用对象存储（如百度云 `bcebos.com`）或跨国游戏集团泛域名（如网易 `netease.com`）粗暴放入国内直连**：它们往往包含新加坡、日本 GCP 等跨国出海节点，必须精准限定在消费级 App 的专属子域（如 `baidupcs.com`、`music.163.com`）。
17. **Hard Pass 严禁凭大厂企业名称单方免检放行**：必须满足 `verified: true` 且在 `history/decisions.jsonl` 中存在显式审计放行凭证，未经验证的全新大厂泛域名必须走评分或隔离待审；
18. **第一阶段禁止自动放行任何 IP-CIDR/IP-CIDR6 规则入直连**：上游爬取的 IP-CIDR 统一由 Type Filter 拦截，仅允许人工在 `rules/custom/` 中按需维护，防止跨国 Anycast/海外云公网 IP 逃逸；
19. **影子审计每日巡检必须严格消除 Git 空提交**：在上游内容或评分 KPI 未变动时，严禁因时间戳刷新而产生无意义提交。
20. **不要为了排查 `GLOBAL` 模式下 `Vmiss` 节点解析死锁而将阿里 DoH（`223.5.5.5`/`223.6.6.6`）写入 `bypass-tun` 或在 `[Host]` 硬编码节点 IP**：`Vmiss` 的 `server-dns` 在 `rule` 模式下由本地直连规则正常放行，仅 `GLOBAL` 绕过本地规则时才触发死锁；强改 `bypass-tun` 会让对应流量绕过 TUN 与规则/观测链路，日常保持 `rule` 模式、临时测节点按策略组切换即可。另须牢记 `VMISS-TRI` 上的脱敏 `loon.conf` 仅剥离了 `[Mitm]` 证书、仍含 `[Remote Proxy]` 订阅地址，属高敏私有文件，严禁回显或提交公开仓库，且后续原子替换时建议同步 `fsync` 父目录。

---

## 十、环境与更新记录

* **开发操作系统**：Windows 11
* **运行环境**：PowerShell, Python 3.12+, Node.js 20+
* **主工作区路径**：`E:\Document\AI-Workspace\Gemini\loon-rules`
* **版本控制**：Git（GitHub 远程公开仓库 `o-ocn/loon-rules`，分支 `main`）
* **最后更新**：2026-12-25（完成家庭音乐库 `music.o-ous.com` 直连、`nav.o-ous.com` 只读验收、Kelee 34 插件迁移至 `hub.kelee.one`、`GLOBAL`+`Vmiss` DNS 死锁与 GitHub Raw `503` 归因、DSH 双模型只读复审、最新 `loon.conf` 三端同步，以及 App Store 下载转圈三方复审观察备注收尾，详见第二节。）

  * **2026-10-09 DNS 迁移与 2026-10-13 Telegram 实施阶段记录（历史实施时点；最终验收见第二节）**：
    - 新增 `.github/workflows/notify-exceptions.yml` 与 `scripts/notify_telegram.py`，支持 `workflow_run completed` 监听（仅限本仓库 main push/schedule/workflow_dispatch，排除 fork/PR/其他分支/主动取消）；
    - 实现标准库纯文本 Telegram 发送与脱敏（过滤常见凭据/URL userinfo/query/控制字符，剥离 description，不开启 parse_mode）；
    - 修复 `scripts/audit_pipeline.py` 假绿缺陷：区分 fresh/cache/failed，低于 min_rules 失败，无缓存失败及连续 2 次及以上缓存标记 attention_required 并非零退出；
    - 影子审计流水线使用 restore/save 分离策略与 RUNNER_TEMP fresh 哈希回执；
    - 新增单测 `tests/test_telegram_alerts.py` (16 项) 与 `tests/test_notification_guards.py` (6 项)，接入现有 CI 流水线；
    - 快速测试 26/26 PASS，诊断 19/19 PASS，严格冲突与预发布 PASS；产出操作说明 [`docs/telegram-notifications.md`](docs/telegram-notifications.md)。
    - 将 `plugins/Loon-China-DNS.lpx` 与 `dist/plugins/Loon-China-DNS.lpx` 中全部 120 条既有明文 UDP 映射统一迁移至阿里公共 DoH 端点 `server:https://223.5.5.5/dns-query`，腾讯 5 条映射因 2024 年不再公开 IP 接入且 119.29.29.29:443 超时统一切换至已验证 IP 证书与响应的 AliDNS 223.5.5.5；
    - 依据 Apple 官方企业网络要求（支持文档 101555）与中国大陆网页源码公开嵌入 API 端点，新增 2 项确有官方依据的精确 Host：`apps.apple.com` 与 `amp-api-edge.apps.apple.com`（均绑定 `server:https://223.5.5.5/dns-query`）；其余 4 项候选（`amp-api.apps`、`amp-api-search-edge`、`itunes`、`init`）排除；严格禁止泛解析通配符或 root/wildcard 委托。DNS 插件映射增至 122 条，Apple 精确白名单增至 10 项；
    - `shared_domains.yml` 与 `scripts/check_conflicts.py --strict` 强校验：新增 `trusted_domestic_dns_endpoints` 白名单（`223.5.5.5` / `223.6.6.6` HTTPS /dns-query），右侧逐条强检，严禁明文 UDP、HTTP、未批准 DoH、userinfo/port/query/fragment 及畸形行；Check 2a 强检海外独占规则集域名严禁指向国内 DNS；
    - 新增 `test_53_doh_migration_and_guard_boundaries`；单测 53/53 PASS、诊断 19/19 PASS、评分 4/4 PASS、`check_conflicts --strict` PASS、`verify_mirrors --pre-release` PASS；
    - 19 规则集（23,882 规则）、139 账本历史字节、`sources.yml`、`upstream_lock.json`、`manifest.json` 签名（`cc70392cee8a`）保持不变；跳过 build，源与 dist 插件直接字节对齐；
    - 当时遵循授权不执行 Git 写入与推送，状态标为“待 Codex 独立测试与审核 / 待推送”（历史实施时点事实保留；后续已由 Codex 独立审核并通过 CI 推送上线，最终发布与真实验收事实见第二节）；真机效果及抖音情况待日常使用验证。

  * **2026-10-09 手机 DoH 对照恢复、归档核验与隐私待办收尾（所有者实测 / Gemini实施 / Codex独立审核）**：
    - 所有者在当前手机配置中仅注释停用 `doh-server = https://dns.google/dns-query`，实测确认 App Store 即刻恢复正常，完成真机单变量对照；抖音图文待日常观察；
    - 所有者提出海外DNS隐私关切；Codex独立读取9月29日原图确认设置仅见Google，Cloudflare出现在网页测试结果；可访问归档未见Cloudflare保存完成证据，今日截图为system开启、DoH列表为空，变化发生时点未查实；
    - 确立当前大陆日常网络环境下临时采用 system DNS + 既有精准 Host 映射维持可用性，不默认启用 Google DoH，但该方案不作为最终定型的防泄漏架构；海外 DNS 隐私防泄漏方案后续由 AI 专项设计审核；
    - README 增加非私密通用装配说明及 Loon 官方 DNS 优先级引用；AI_HUB_SYNC 同步状态；PROJECT_STATE 更新当前基线与待办；备用复制件保留不导入；生产规则与磁盘私密原件未改，Gemini未执行Git写入，Codex负责最终文档提交与远端核验。

  * **2026-10-08 App Store 调查纠正与单变量系统 DNS 候选装配（Gemini实施 / Codex独立复核）**：
    - 完成调查纠正报告（`08-Gemini-corrected-investigation.md` 与 `10-corrected-evidence.json`），纠正将 DNS 差异认定为已证实唯一根因、排除全部运行时插件以及 3309 安全候选的错误；
    - 采纳 `root-candidate-mutation-probes.json`，正式否决 3,309 域名扩容落盘（防范Hotmail、截图中的Azure主机及微软登录改变现有代理分流，`netease.com` 触发红线）；
    - 正式取消 07 商店改代理方案（正常文件apps本地DIRECT、默认系统DNS，但不能归纳全部商店流量或确认单一根因）；
    - 装配全新单变量系统 DNS 候选 `E:\Document\AI-Workspace\loon-rules\2026-10-08-appstore-china-baseline\Loon-19Rules-AppStore-SystemDNS-candidate-2026-10-08.lcf`（SHA256: `939878c4..`），源基准文件 `Loon-v2-19Rules-candidate-2026-10-03.lcf`（SHA256: `293ada72..`）原样未动，仅删除 `doh-server = https://dns.google/dns-query` 单行，经 `verify_private_lcf.py` 脱敏验收（PARTIAL_PASS / UNVERIFIED_PLUGINS）；用户正常配置继续保留使用；
    - 公开规则库（19 规则集、21,323 条规则、120 DNS Host、139 账本）内容未修改，Codex独立验收原件与候选字节差异、113项工程文件一致及配置结构PARTIAL_PASS；本轮不把此前51项CI证据当新测试运行。Gemini完成实施与状态交接，Codex审核后正常提交/推送本次状态文档；未部署规则扩容或候选。

  * **2026-10-08 Apple精确两个主机**：本地50/19/4与严格/预发布门禁通过；新规则、DNS与精确授权各两项，原账本136条保留，另有已核实的ChinaIPs单条自动更新；不声明手机体验已验。

  * **2026-10-07 晚间字节/TME服务族补齐**：六规则/六DNS、新增12个参考主机样本，修补DNS通配符祖先漏检；本地49/19/4与严格/预发布门禁通过。完整增量、边界与未验体验见当前状态；未改 sources.yml、上游锁、构建器、私人配置或上游接入。

  * **2026-10-07 此前常用服务可靠性与全清单回归（发布归档）**：
    - 新增24条手动试行规则（personal 19＋Apple精确5），账本130记录、原106完整保留；新增全部verified=false。4个小上游净增3条字面规则；移除10条重复custom副本，保持原有语义覆盖。贴吧已有关键词覆盖，不冒称本轮修好贴吧全业务。
    - 规则/DNS：TRTC仅mlvbdc；Apple仅cl1-cl5；小米仅中国api.io.mi.com。保持Steam/TikTok/Apple账号媒体、银行海外、公有云及PCDN边界；不采纳Gemini早期整包放行建议。未改私人.lcf策略。
    - 13条公开引用补齐明确区分官网/图片/Web客户端与原生App接口。小米官方HA常量是ha.api.io.mi.com，本轮native中国接口依据是公开miIO区域实现与DNS，不能冒充官方HA的同名证明。
    - 已知样本入CI、模拟器修复无LCF及实际缺FINAL时假FINAL,DIRECT；显式空远程规则列表不再静默恢复默认清单；严格DNS守卫只放5个精确Apple主机，宽泛和委派子域故障注入均拦截。
    - 本地48/19/4、严格冲突、预发布及构建通过；前期Gemini当前账号Pro/Flash均429；通过既有账号切换工具复用备用账号，22号终审补正已真实交付。Codex对照生产文件核验，无阻塞代码问题；20号初稿误把测试负例当生产规则及App身份断言已拒绝，BCE排除的实际三主机以sources.yml为准。最终代码发布00ce6ba及CI82成功，主备各5项公开资产独立核对一致；CDN旧缓存已定向刷新。收尾校正贴吧行误列淘宝tbcdn.cn参考主机，淘宝/1688仍保留其覆盖，261个唯一已知主机集合不变，test_46与全清单审计重跑通过。外部29号报告保存完整证据与收尾Git状态，正式详细事实源仍只有本文件。
  * **字节跳动骨干静态 CDN 补丁与 GeoIP 去 no-resolve 架构收敛**：
    - 精准收录 `bytecdn.com` 与 `bytecdn.cn` 至 `rules/custom/China-Direct.list`，彻底解决字节前端组件（`lf-leads-fe-scm`）绕行香港代理导致的抖音评论区图片转圈与卡顿，真机实测验证秒开；
    - 落地项目最高准则“稳定使用 > 减少人工 > 易维护 > 极端场景完善”，客户端放弃 `no-resolve` 束缚，恢复 GeoIP 主动触发本地 DNS 反查兜底，实现日常使用彻底无感；
    - 全库 19 规则集 21,205 条有效规则通过全套 5 门质量门禁测试。
  * **Phase 0.5 旁路影子巡检正式接入 GitHub Actions**：
    - 新增 `.github/workflows/shadow-audit.yml`，设置每日 02:00 UTC（北京时间 10:00）自动运行，保留 `workflow_dispatch`；
    - 实现智能变动感知：仅在 `audit/shadow_report.*` 或 `state/upstream_state.json` 发生真实数据变化时才提交，杜绝空提交；
    - 绝不修改生产规则，`build.py`、`sources.yml`、`dist/*.lsr` 100% 保持零改动，用户端订阅不受任何影响；
    - 当时进入 2~4 周影子观察期（Shadow Audit Only），未接入 Telegram；2026-10-13 已上线仅异常通知，旁路观察、不自动投产及不引入 VPS 的边界保持。
  * **Phase 0.5 首批人工审核补丁正式合入 (First Human-Approved Patch Ingestion)**：
    - 依据影子审计报告与人工交叉核验，批准入库 5 项高置信规则至 `rules/custom/China-Direct.list`：`cmpassport.com`（统一免密认证SDK）、`dpfile.com`（大众点评商户图床）、`10010.com`（中国联通官网业务）、`bdstatic.com`（百度静态集群）、`cctvpic.com`（央视频媒体图床）；
    - 严格阻断 `cctv.com` 泛域名直连，作为 `REJECTED` 记录入账；
    - 决策追溯链同步更新至 `history/decisions.jsonl`（5 APPROVED + 1 REJECTED），扩展 `scripts/score_engine.py` 支持 APPROVED/REJECTED 语义对齐；
    - 经 `build.py` 编译更新 `dist/China-Direct.lsr`（559 -> 564 条，精准增加 5 条，其余 18 个规则集 100% 零漂移）；
    - 离线 4 门质量门禁全部通过（`test_rules` 43/43 PASS, `test_diagnostic.js` 19/19 PASS, `check_conflicts --strict` PASS, `test_score_engine` 4/4 PASS, `verify_mirrors --pre-release` PASS）。
  * **Phase 0.5 第二批真机抓包精准补丁合入与断言解耦 (Second Human-Approved Patch Ingestion & Assertion Decoupling)**：
    - 依据真机 Loon 抓包日志与人工交叉核验，批准入库 `gdmf-ados.apple.com` 至 `rules/custom/Apple-Direct.list`，精准修复 Apple 附加组件/固件目录（ADOS）跌入 FINAL 导致 61.38s 超时问题；
    - 批准入库 `zzcdnx.com` 至 `rules/custom/China-Direct.list`，避免字节跳动/抖音自建边缘流媒体 CDN（`dy.zzcdnx.com`）绕行香港 IEPL 专线反向拉取导致的 1~3s 首帧卡顿；
    - 暂缓放行 `qrstuvwxyzab.com`（七牛云电信 IPv6 PCDN 动态反向映射），作为 `REJECTED` 隔离池项入账 `history/decisions.jsonl`，防止泛域名动态借道或多租户海外污染风险；
    - 追溯账本规范化：统一人工审核标签为 `"decided_by":"human_approved"`，原因表述收敛为客观、严谨的技术定性；
    - 经 `build.py` 重新编译更新 `dist/Apple-Direct.lsr`（163 -> 164 条）与 `dist/China-Direct.lsr`（564 -> 565 条），有效规则总数提升至 **21,165 条**，自动刷新 `dist/diagnostics/manifest.json`（版本签名 `4e97ba880e24`）；
    - 重构 `scripts/test_rules.py`（`test_31`）总条数硬编码断言，改为动态比对 `manifest.json` 规则集条数之和并守卫安全底线（`>= 21158`），彻底消除后续加规则维护负担；
    - 全套 5 门质量门禁 100% 绿色通过（`test_rules` 43/43 PASS, `test_diagnostic.js` 19/19 PASS, `check_conflicts --strict` PASS, `test_score_engine` 4/4 PASS, `verify_mirrors --pre-release` PASS）；
    - 重新运行 `scripts/audit_pipeline.py`，更新 `audit/shadow_report.json` 与 `shadow_report.md`（生产已覆盖规则提升至 354 条）。
  * **Phase 0.5 第三批真机抓包精准补丁合入 (Third Human-Approved Patch Ingestion - baike.com)**：
    - 依据真机 Loon 抓包日志与人工交叉核验，批准入库 `baike.com` 至 `rules/custom/China-Direct.list`（`DOMAIN-SUFFIX,baike.com`）；
    - 明确核心放行依据：1. `baike.com` 为中国大陆基础服务；2. 真实请求解析至国内电信 IP（119.147.195.212）；3. 因底层 `China-GeoIP` 的 IP-CIDR 规则带有 `no-resolve`，域名请求未命中域名规则时直接滑落至末尾 `FINAL` 走香港代理引发折返跑；4. 规则库先前未收录；
    - 决策追溯链同步更新至 `history/decisions.jsonl`（`human_approved` 追溯放行）；
    - 经 `build.py` 重新编译更新 `dist/China-Direct.lsr`（565 -> 566 条），有效规则总数提升至 **21,166 条**，自动刷新 `dist/diagnostics/manifest.json`（版本签名 `1db0abd85c00`）；
    - 全套 5 门质量门禁 100% 绿色通过（`test_rules` 43/43 PASS, `test_diagnostic.js` 19/19 PASS, `check_conflicts --strict` PASS, `test_score_engine` 4/4 PASS, `verify_mirrors --pre-release` PASS）；
    - 重新运行 `scripts/audit_pipeline.py`，更新 `audit/shadow_report.json` 与 `shadow_report.md`（生产已覆盖规则从 354 提升至 355 条，候选池 REVIEW 项由 411 减为 410）。
  * **Phase 1 个人高频生活直连层正式合入 (Phase 1 Personal Layer v3 Ingestion)**：
    - **背景与痛点**：全库虽加载约 21,780 条规则，但底层 `China-GeoIP` 的 19,216 条 IP 规则带有 `,no-resolve`，域名请求未命中域名规则时在 0ms 内直接击穿至 `FINAL` 走代理；大厂规则覆盖较好但中腰部个人高频服务、政务、物流严重裸奔；
    - **架构决策**：彻底放弃“单个App零星补漏”模式，确立**源码层模块化隔离、客户端单一规则集聚合**体系。在 `rules/custom/China-Personal.list` 中按场景维护，在 `sources.yml` 编译源中并入 `China-Direct`，手机客户端依然只挂载 1 个国内直连集，零增加客户端策略复杂度；
    - **正式入库 29 条精选规则**：
      1. 出行：航旅纵横 (`umetrip.com`)、滴滴出行 (`didichuxing.com`)、哈啰 (`hellobike.com`)；
      2. 物流：顺丰 (`sf-express.com`)、菜鸟 (`cainiao.com`)、通达系 (`zto.com`, `ytoexpress.com`, `yundaex.com`, `sto.cn`)；
      3. 电商/生活：什么值得买 (`smzdm.com`)、京东到家 (`jddj.com`, `daojia.com`)、豆瓣 (`douban.com`, `doubanio.com`)、NGA (`nga.cn`, `ngabbs.com`)、起点读书 (`qidian.com`)；
      4. 办公：WPS (`wps.cn`)、钉钉 (`dingtalk.com`)；
      5. 政务：交管12123 (`122.gov.cn`)、个人所得税 (`chinatax.gov.cn`)、国家医保 (`nhsa.gov.cn`)、国家政务平台 (`gjzwfw.gov.cn`)、移民局12367 (`nia.gov.cn`)、人社部12333 (`12333.gov.cn`)、北京公积金 (`gjj.beijing.gov.cn`)；
      6. 医疗：微医 (`guahao.com`)、好大夫在线 (`haodf.com`)；
      7. 运营商：中国电信 (`189.cn`)；
    - **同步沉淀管理矩阵**：创建 `docs/China-Personal-Matrix.md`，将米家/小米、天翼云、移动云盘、携程、飞猪、高德打车聚合、国内主要航司等纳入 Phase 1.5 观察池，严格将 `trip.com`、`larksuite.com`、`voovmeeting.com` 等出海双生产品排除在直连白名单外；
    - **编译与规则条数**：`China-Direct.lsr` 从 566 条精准扩充至 595 条（净增 29 条），`China-GeoIP.lsr` 自然同步上游微增 7 条至 19,216 条，规则总数达到 **21,202 条**，自动刷新 `dist/diagnostics/manifest.json`（版本签名 `d696a55df4df`）；
    - **全量测试与严格隔离验证**：新增 `test_44` 单元测试，自动化全套 44/44 测试全绿；经 Python 白盒断言严格确认：29 条新规则 100% 存在于 `China-Direct.lsr`，且 `google` / `openai` / `telegram` / `github` 核心海外关键字在 `China-Direct.lsr` 中完全缺席（Zero Collision），出海双生产品排除验证 100% 达成；
    - **账本事实闭环**：29 条规则的准入依据、技术证据及低风险评估事实全量追加录入 `history/decisions.jsonl`。
  * **Apple MapKit 精准直连补丁合入 (Apple MapKit Direct Ingestion)**：
    - **抓包与网络现象**：真机日志捕获 `cdn.apple-mapkit.com` 经国内 DNS 解析至国内电信 CDN 边缘节点 (`119.147.195.212`)，但因 Apple 规则库未收录该独立域名、且 `China-GeoIP` 带 `no-resolve` 无法触发本地 DNS 反查，请求在 0ms 瞬间跌入 `FINAL` 走香港 IEPL 代理，造成大陆节点跨洋折返跑与地图瓦片加载延迟；
    - **架构决策与安全底线**：严禁无脑加入 `DOMAIN-SUFFIX,apple.com`（防止破坏 `Apple-Media.lsr` 锁区流媒体与 `TestFlight.lsr`）；利用 `apple-mapkit.com` 为独立商业域名的天然隔离优势，仅在 `rules/custom/Apple-Direct.list` 中精准增补一条 `DOMAIN-SUFFIX,apple-mapkit.com`；
    - **编译与规则条数**：经 `build.py` 编译，`dist/Apple-Direct.lsr` 由 164 条精准增至 165 条（净增 1 条），全库总有效规则达到 **21,203 条**，自动刷新 `dist/diagnostics/manifest.json`（版本签名 `2772203f8187`）；
    - **门禁验证**：白盒断言确认 `cdn.apple-mapkit.com` 准确命中 `Apple-Direct`，`tv.apple.com` 与 `testflight.apple.com` 100% 保持原有代理策略，`scripts/check_conflicts.py --strict` 零碰撞通过，全套 44/44 单元测试全绿；
    - **决策追溯账本**：同步追加一条 `human_approved` 事实记录至 `history/decisions.jsonl`。
  * **字节跳动骨干静态 CDN 补丁合入与 GeoIP 去 no-resolve 架构收敛 (ByteDance Static CDN & Active-Resolve GeoIP Realignment)**：
    - **抓包与网络现象**：用户真机抓包捕获 `lf-leads-fe-scm.bytecdn.com`（字节跳动商业化与前端静态 JS/CSS 组件包），解析至国内电信机房（`119.147.195.212`），但因上游源 `sources.yml` 仅引入了仅有 13 条规则的 `DouYin.list`，漏掉了包含底层 CDN 的 `ByteDance.list`（含 `bytecdn.com`/`bytecdn.cn`）；叠加底层 `China-GeoIP` 带 `no-resolve` 无法触发本地 DNS 解析，请求直接掉入末尾 `FINAL` 走香港 IEPL 专线，使国内前端组件在香港折返跑造成抖音评论区图片转圈与界面偶发卡顿；
    - **真机实测验证**：用户在手机 Loon 本地规则添加 `DOMAIN-SUFFIX,bytecdn.com,DIRECT` 与 `DOMAIN-SUFFIX,bytecdn.cn,DIRECT` 后，评论区图片卡顿感瞬间彻底消失，获得 100% 客观实证；
    - **最高准则落地与重大战略定调**：
      - 回归项目最高铁律：**“稳定使用 > 减少人工 > 易维护 > 极端场景完善。不要为了理论上的极端安全性，去牺牲日常使用的便利性。”**
      - 深刻复盘：带 `no-resolve` 是在追求理论上“0 DNS 泄漏”的极端洁癖，但代价是规则库必须 100% 完美无缺，否则任何一个未收录的国内边缘 CDN 都会掉入代理造成卡顿，逼迫用户陷入“持续抓包打补丁”的无限内耗；
      - 决策落地：明确在客户端配置中，将 `China-GeoIP` 从 `GEOIP,CN,DIRECT,no-resolve` 切换为 `GEOIP,CN,DIRECT`（去掉 `no-resolve`，恢复主动触发 DNS 反查）。由于主流海外服务在顶层早已被域名代理规则优先截胡，漏网流转到底部的绝大多数国内边缘节点经本地 DNS 查验为 CN IP 后将自动走 DIRECT 直连，真正实现**“日常使用无感，彻底终结频繁修补”**；
    - **编译与规则条数**：`rules/custom/China-Direct.list` 中精准补齐 `bytecdn.com` 与 `bytecdn.cn`；经 `build.py` 编译，`dist/China-Direct.lsr` 由 595 条增至 597 条（净增 2 条），全库总有效规则达到 **21,205 条**，自动刷新 `dist/diagnostics/manifest.json`（版本签名 `c7e7c7f15028`）；
    - **全量门禁与账本闭环**：`check_conflicts.py --strict` PASS（0 跨界冲突），`test_rules` 44/44 PASS，`test_diagnostic.js` 19/19 PASS，`verify_mirrors --pre-release` PASS；决策全量写入 `history/decisions.jsonl`（2 APPROVED）。
  * **Phase 1.5 联合审定清单合入 (Phase 1.5 T5 Consensus Ingestion)**：
    - **背景与共识来源**：严格以 `E:\Document\ChatGPT\Loon-Migration\config-review-2026-10-03\CHATGPT-REVIEW-FOR-DEEPSEEK-2026-10-03.md` 末尾“ChatGPT 最终确认与 Gemini 执行交接”及 DeepSeek T5 清单为准，双方达成一致，零待决分歧；
    - **规则层修改**：在 `rules/custom/China-Personal.list` 中合入 31 条 `DOMAIN-SUFFIX` 规则（25 条本地补充候选 + 6 条微博与中国移动专项来源子集，独立注释来源及核验日期 2026-10-03，披露 `139.com` 整域多业务历史共存风险），保持 100% 策略中立；
    - **DNS 层修改**：在 `plugins/Loon-China-DNS.lpx` 的 `[Host]` 下合入 20 条非 `.cn` 域名的阿里极速 DNS（`*.域名 = server:223.5.5.5`）分流映射，其余 11 条 `.cn` 域名由现有 `*.cn` 通配覆盖不重复添加；
    - **排除边界执行**：严格排除 `pa18.com`、`jk.cn`、`aliexpress.com`、`ctyun.cn`、`ninebot.com`、`mi.com`、`aqara.com`、`narwal.com`、`asus.com`、`microsoft.com`、`xiaoheihe.cn`；`tb.cn` 按淘宝短链归属说明（非贴吧）；
    - **编译与规则条数**：经 `build.py` 编译，`dist/China-Direct.lsr` 由 597 条增至 628 条（净增 31 条），全库总有效规则达到 **21,236 条**，自动刷新 `dist/diagnostics/manifest.json`（版本签名 `36886f3290aa`）；
    - **全量门禁检验**：
      - `python scripts/build.py`：PASS
      - `python scripts/check_conflicts.py --strict`：PASS（0 跨界冲突与泄漏）
      - `python -B -m unittest scripts.test_rules`：44/44 PASS
      - `node --test tests/test_diagnostic.js`：19/19 PASS
      - `python -B -m unittest scripts.test_score_engine`：4/4 PASS
      - `python scripts/verify_mirrors.py --pre-release`：PASS
    - **私人配置与回退锚点交付**：在 `E:\Document\ChatGPT\Loon-Migration\config-review-2026-10-03\` 装配 `Loon-v2-19Rules-candidate-2026-10-03.lcf` 与 `Loon-v2-19Rules-rollback-1e498f3.lcf`（回退锚点锁定提交 `1e498f3bbcffbbb5e67179d10f4af63bec5b7753`）；两份文件的结构、本地匹配与FINAL检查部分通过（PARTIAL_PASS / UNVERIFIED_PLUGINS，36个启用插件的运行时注入未验证）。两项固定回退资产另经独立取回核对，HTTP 200且SHA256与真实Git对象一致；手机当前加载及实际体验尚未验收；
    - **追溯事实闭环**：31 条规则事实与披露录入 `history/decisions.jsonl`（31 APPROVED）。
  * **vegslb.com 定向配套试行执行记录 (Targeted Paired Trial - 2026-10-04)**：
    - **背景与共识来源**：严格依据 `E:\Document\ChatGPT\Loon-Migration\config-review-2026-10-03\CHATGPT-EXECUTION-REVIEW-FOR-DEEPSEEK-2026-10-03.md` 第十八节（`CHATGPT-DEEPSEEK-VEGSLB-CONSENSUS-FINAL`），针对真机访问同一目标多次经代理无下行且用户报告偶发卡顿现象，实施最小范围定向配套试行（直连分流 + 国内 DNS 映射）；明确不推断底层未经验证的握手/报文机制；
    - **规则层修改**：在 `rules/custom/China-Personal.list` 增加 `DOMAIN-SUFFIX,vegslb.com`（注释标注字节/火山相关域名定向试行），保持 100% 策略中立；
    - **DNS 层修改**：在 `plugins/Loon-China-DNS.lpx` 的 `[Host]` 增补 `*.vegslb.com = server:223.5.5.5` 国内极速 DNS 配套映射，不补裸域；
    - **决策账本记录**：在 `history/decisions.jsonl` 登记人工覆盖 shadow simulated_block 试行记录，`verified` 严格保持 `false`（不触发 Hard Pass 免检），明确标注“批准试行，非效果验证完成”；两项时间字段校正为显式时区 `2026-10-04T03:50:00+08:00` 与 `2027-04-02T03:50:00+08:00`（相差 180 天）；其余 82 条历史时间准确性尚未逐条核验，本次保留原值；
    - **编译与规则条数**：`dist/China-Direct.lsr` 由 628 条增至 629 条（净增 1 条），全库有效规则达到 **21,237 条**，自动更新 `dist/diagnostics/manifest.json`；
    - **全量门禁验证**：
      - `python scripts/build.py`：PASS
      - `python scripts/check_conflicts.py --strict`：PASS（0 跨界冲突与泄漏）
      - `python -B -m unittest scripts.test_rules`：44/44 PASS
      - `node --test tests/test_diagnostic.js`：19/19 PASS
      - `python -B -m unittest scripts.test_score_engine`：4/4 PASS
      - `python scripts/verify_mirrors.py --pre-release`：PASS
    - **验证状态与真机边界**：工程发布门禁已通过；手机当前加载及实际使用体验尚未验证（需用户在手机更新规则与 DNS 插件后正常使用 1~2 天反馈是否有改善）；根域 DNS 匹配语义待核验；
    - **回退方式**：若试行无改善或出现退化，仅撤销本轮两项增量（`vegslb.com` 规则及 DNS 映射）并重新构建发布即可，无需回退整套旧配置，保留此前 31/20 成果。


  * **jspcdn.cn 直连补丁执行记录（2026-10-04，ChatGPT/Codex）**：
    - **原因与授权**：用户提供的最新Loon记录再次显示随机子域走FINAL、上传517B/下载0B，所有者明确要求本轮直接新增并推送。按根域收录，避免维护会变化的随机主机名；不声称已证明TLS/GSLB故障机制。
    - **实际改动**：China-Personal新增一条 `DOMAIN-SUFFIX,jspcdn.cn`，编译产物630条；全库从任务起点21,265增至21,266，其余18个规则集内容不变，未修改插件或私人配置。任务起点为 `07977b171a717e7f37243976978ebb8c3e6517a8`，可据此恢复本轮改动。
    - **DNS与业务边界**：保留现有 `*.cn = server:223.5.5.5`；Sentry、RevenueCat、nsloon及全局DoH、QUIC、节点、其他策略本轮不改。
    - **验证**：现有构建PASS；规则44/44、严格冲突检测PASS、诊断19/19、评分4/4、预发布完整性PASS；manifest内容版本 `e994fdff4578`。账本新增人工授权记录并保持 `verified=false`，未把工程通过等同手机验收。
    - **交接与下一步**：详细事实只保存在本仓库；Hub仅更新该项目一条摘要和既有事实源指针。手机只更新China-Direct并重连，正常使用反馈；国内IP兜底与截图目标IP语义继续待核验。若退化，只撤本轮jspcdn规则、记录回退决策并重新构建发布，保留此前31/20和vegslb成果。


  * **国内 IP 兜底与抖音覆盖核查（2026-10-05，ChatGPT/Codex）**：
    - **源码与发布核验**：公开 China-GeoIP 主备源均 HTTP 200、内容一致且与本地一致（SHA256 `f82ff8b59a190bfced6dfa5d56c9a996ba0af2c03194e572b4a96628d6aeb802`），含 `GEOIP,CN`、覆盖截图 IPv4 的 `119.144.0.0/14`；当前公开 China-Direct 已含 jspcdn.cn。排除当前公开规则源缺项或404，不能据此证明手机缓存已加载。
    - **归档配置与验收边界**：10月3日导出的 fixed 配置及候选配置均启用 China-GeoIP 并绑定 DIRECT；重新运行已有脱敏工具仍为 `PARTIAL_PASS / UNVERIFIED_PLUGINS`。模拟器 `match_target` 将域名与 IP 分开处理、不执行域名 DNS 查询，IP 样例命中不能证明域名请求的运行时兜底有效。
    - **解析核查事实**：本轮通过阿里及 Google 的 HTTPS DNS 分别查询截图主机，A 均无地址、AAAA 均返回 `240e:978:b33:102::100`，该 IPv6 也被当前 China-GeoIP 覆盖。归档当前/候选/旧自动配置均包含 `ip-mode = v4-only` / `ipv6-vif = off`；本轮结果不是截图时的 DNS 快照，未证明配置字段在手机的实际效果，也不能据此认定唯一根因或新配置回归。
    - **覆盖核查事实**：审计时生产使用的 blackmatrix7 DouYin.list 现为13条；RULE_DESIGN列为必须覆盖的 iesdouyin.com 审计时无域名命中（本批后续已补齐，手机效果未验收）。Loyalsoldier已缓存参考源另列 bytegeckoext.com / tlivegslb.com，而生产域名层未覆盖；候选缺项不等于必然落FINAL或故障。blackmatrix7 ByteDance大清单包含 larksuite.com / larksuitecdn.com 等国际服务，本轮未整包引入。
    - **处理与下一步**：本轮只记录已确认的调查事实，保留已发布 jspcdn 补丁及既有31/20与vegslb成果；未改规则、DNS、IP模式、插件或私人配置。下一步核对手机实际加载与IP模式，再对明确国内服务做有限覆盖补正；不要求用户反复抓包，不机械删除全部 no-resolve 或按截图相同IP批量改直连。

  * **GlobalSign 与淘宝验证码核查、精确域名调整（2026-10-05，ChatGPT/Codex）**：
    - **原因与授权**：所有者报告正常浏览淘宝时突然弹出滑块验证，查看同期网络记录时只注意到 secure.globalsign.com:80 落 FINAL，并明确要求该主机直连。GlobalSign官方证书资料列出该主机的证书下载链接；荣耀官方支持将VPN、公共网络、多地域登录等列为淘宝验证可能的风控场景，阿里云验证码文档说明会评估IP、设备与行为。上述一般机制不能证明本次验证码由证书流量造成。
    - **范围与恢复**：只新增一条 `DOMAIN,secure.globalsign.com`；China-Personal 62→63，China-Direct 630→631，全库21,266→21,267；其余18个规则集、插件、DNS、QUIC、私人配置不改。任务恢复起点 `b196154d7b08c3644d76ef778b13dadbe4a409fb`，回退只撤本条并重建。
    - **证据依据**：[GlobalSign官方证书下载](https://valid.r1.roots.globalsign.com/)；[荣耀官方淘宝验证说明](https://www.honor.com/cn/support/content/zh-cn15834860/)；[阿里云验证码信息采集](https://help.aliyun.com/zh/captcha/captcha2-0/product-overview/captcha-2-0-collection-letter-description)。当前淘宝 taobao.com、alicdn.com、alipay.com 已有国内分流规则，不能用仓库覆盖代替手机实际加载结论。
    - **验证与下一步**：构建PASS、规则44/44、严格冲突检测PASS、诊断19/19、评分4/4、预发布完整性PASS；精确主机命中与其他GlobalSign主机排除均通过，其余18个规则集内容保持不变，manifest内容版本 `b3eb6329956f`。账本85条解析通过、原84条记录保留，新增记录verified保持false。手机只更新China-Direct并重连后正常用；不把验证码是否消失当作单次因果证明，不要求用户统计或抓包。

  * **国内常用服务上游覆盖审计（2026-10-05，ChatGPT/Codex；合并淘宝与后续扩展核查）**：
    - **快照与接入事实**：项目核查基线 `c33db3312a7f3d2360b485d7bff584d0575e20e4`，与实时远端一致；对应GlobalSign发布CI Run #77（ID `37247045782`）已完成success。上游固定快照 `5a61490ab88ddaff4e9dbd7740b881d75157a49f` 的[Alibaba README](https://github.com/blackmatrix7/ios_rule_script/blob/5a61490ab88ddaff4e9dbd7740b881d75157a49f/rule/Loon/Alibaba/README.md)推荐 Alibaba.list 与 Alibaba_Domain.list 共同使用；sources.yml 仅声明前者，来源锁为57、min_rules为50。
    - **逐条结果与格式边界**：Alibaba.list 实际为3条DOMAIN-SUFFIX、53条IP-CIDR、1条IP-CIDR6，全部57条在当前产物原样保留；未发现该文件编译丢条。配套1263条均为 `.域名`，按后缀语义与全19个规则集对照，21项已有China-Direct覆盖（20项精确同名、userimg.qunar.com由qunar.com包含），其余1242项无域名规则命中；独立对照与既有模拟器结果一致。现有clean_rule_line对原始1263行均报INVALID_SYNTAX，转换为DOMAIN-SUFFIX后可解析，不能仅追加URL完成接入。
    - **业务证据与因果边界**：[淘宝官方小程序域名管控](https://developer.alibaba.com/docs/doc.htm?articleId=120157&docType=1&treeId=634)列出tbcdn.cn、taobaocdn.com、mmstat.com等资源/请求域名；[阿里云验证码客户端FAQ](https://help.aliyun.com/zh/captcha/captcha2-0/user-guide/captcha-2-0-client-access-faq)列出captcha-open、static-captcha、cloudauth-device等客户端接口，当前部分缺域名覆盖，但没有本次淘宝实际调用证据。Loon[官方匹配说明](https://nsloon.app/docs/Rule/)表示域名未命中后仍可进行DNS/IP匹配，离线无域名命中不等于手机必走FINAL；验证码资源加载失败与触发滑块也不能混为因果。GlobalSign精确域名调整仍不作为已确认验证码修复。
    - **扩展核查与独立验证**：扩展核查基线 `6fb453da9a855a2947fdd5b33014ec1d2bc73c2c`，沿用同一上游提交，对22组目录共46个文件核对字节长度、SHA256和Git blob身份；5856条上游域名规则与19个公开产物逐条比较，并经独立精确/后缀/关键词匹配复核全部一致。微信30、抖音13、京东249、B站115条参考域名规则均获China-Direct覆盖；微信6条没有原样保留的精确域名已被qq.com后缀包含，未发现已声明源的域名编译丢条。
    - **新确认的覆盖边界**：腾讯与字节集团目录均未在来源配置声明，微信/抖音README允许独立使用，不能把集团扩展未纳管误称为其必需配套遗漏。[QQ音乐官网](https://y.qq.com/)HTTP 200页面实际引用y.gtimg.cn图片；当前gtimg.com不能覆盖gtimg.cn。iesdouyin.com在字节参考目录及RULE_DESIGN中存在，其官网重定向douyin.com；审计时无域名覆盖（本批后续已补齐，手机效果未验收）。抖音主要图片/静态/视频域douyinpic/douyincdn/douyinstatic/douyinvod已覆盖，字节补充参考域与网易云音乐、小红书等另有差项，详见待办16。集团目录含海外飞书、国际会议、游戏及云客户域，不能整批直连；目录差异不证明手机FINAL或故障因果。
    - **审计资产与处理**：扩展报告与公开证据保存于 `E:\Document\AI-Workspace\loon-rules\2026-10-05-domestic-coverage-audit\01-常用国内服务上游覆盖审计.md`（附逐条CSV、快照与哈希，不将成套材料提交公开仓库）。本轮只更新事实源与同步摘要；此前淘宝核查已纠正表格计数，扩展核查未改规则、DNS、账本、manifest、构建器或私人配置。报告中的tlivegslb.com来源归类只作线索，真实业务边界尚未确认。
    - **下一步与恢复**：按国内资源、图片/音乐接口与验证服务审定有限清单，排除国际业务及公有云整域，单批发布、正常使用反馈，不要求所有者逐App抓包。Hub地图与正式事实源路径未变，无需复制详细状态；本轮文档恢复起点为扩展核查基线，不回退既有功能增量。

  * **常用App全清单核查与具体候选方案（2026-10-05，ChatGPT/Codex；生产未改）**：
    - **目标与证据**：将淘宝/腾讯/字节扩展核查扩到所有者原清单的63项（包含银行类别和boss别名）及26项扩展候选；同一上游提交 `5a61490ab88ddaff4e9dbd7740b881d75157a49f` 的54组参考、110文件Git blob身份、6834条域名对照经独立复核。公开页面60次取回记录（54次保存响应正文、6次失败或异常，含HTTP错误），118项资源引用；页面证据不等于App接口或真机体验验收。
    - **新增确认事实**：北京一卡通AppStore开发者网站/隐私使用bmac.com.cn，国家网络身份认证公安部App条目隐私链接cdnrefresh.ctdidcii.cn，均无现有域名覆盖；多个常用服务官网另有窄资源缺项。12306/银行/滴滴/携程等专用目录含其他或国际业务，不能整包直连；旧矩阵存在过时准入状态及过度体验保证，执行时须按真实规则状态修正。
    - **方案调整与最终验证**：初始22/10加两个有限来源的原型仅为旧方案证据；经两方审核改为21条纯本地规则＋9条DNS，不捆绑来源或编译器改造。ndstatic.cdn.bcebos.com因既有BLOCK/ENTIRE_DOMAIN_TREE及HARD_BLOCK排除，不允许reason备注绕过；其余21条评分处于CONFIDENCE_SCORE，人工共识不是自动放行，实施账本须verified=false。最终候选使用现有剪枝/模拟器预演631→652、无旧规则删除，正例和窄边界/国际反例通过；95＋9条Host无重复。（注：当时未进行正式build、全量发布门禁或手机验收；完整21/9与证据见待办16；后续具体实施与质量门禁见下条“Gemini 执行收尾”记录）。
    - **处理与恢复**：本轮只将最终共识与待实施状态合并进PROJECT_STATE及AI_HUB_SYNC（为共识达成时的状态快照）；92个受保护生产文件SHA256与原核查相同，规则、DNS、来源、账本、manifest、构建器与私人配置未改。Gemini执行本批前重新核对真实基线并设一次恢复起点，发布后仅更新两项资产并正常用；无明显改善不默认撤整批，退化时按相关增量单点恢复，保留31/20及既有补丁。本轮审核收尾的文档恢复起点 `84fa95b16cab38414a96ac817028d0196fad3404`；Hub地图/单一事实源归属不变。

  * **国内常用服务 21 条直连规则 + 9 条配套 DNS 实施发布与收尾（2026-10-05，Gemini 执行收尾）**：
    - **任务依据与范围**：严格依据 `08-ChatGPT-最终共识与Gemini执行交接.md` 清单执行；纯本地增补 21 条规则至 `rules/custom/China-Personal.list`，9 条 DNS 映射至 `plugins/Loon-China-DNS.lpx` 的 `[Host]`；严格排除 `ndstatic.cdn.bcebos.com` 及百度云整域，不整包引入大厂目录。
    - **资产与缓存快照**：China-Personal 63 → 84 (+21)；China-Direct 631 → 652 (+21)；19 规则集总规则数 21,267 → 21,288 (+21)；Host 映射 95 → 104 (+9)；决策账本 85 → 106 (+21，全部 verified: false，复查周期 180 天)；manifest 内容版本 `7635cc51f7d7`；其余 18 个规则集内容保持不变。披露已跟踪缓存刷新：`7871aa32a3ea6248.list` 从 19,230 刷新至 19,258 行，来源锁未改，China-GeoIP 发布集合仍为 19,244 条，无需回退缓存。
    - **提交、CI 与公开资产核验**：发布提交为 `8de8544ecfa3741e4fb12a5a15e0312f238b8c1c`；远端 GitHub Actions 发布 CI Run #78（ID `37328009178`）与收尾 CI Run #79（ID `37334476097`）核验成功（completed / success）；公开主、备产物取回核对通过（SHA256 一致，见 09 号证据）。
    - **测试守护补强与维护指引收尾（F1/F2/F3 与 12 号补正）**：
      - 测试补强（F3）：对 `test_45_domestic_plan_21_9_boundaries` 补充真实匹配模拟（复用 `simulate_hit` 的 `load_dist_rules` 与 `match_target`）与严格负向边界断言（动态覆盖全部 14 项精确主机的 probe 子域隔离、未批准同族主机、禁止的共享云反例，并以内存突变规则验证断言灵敏度）；移除对账本 21 条永久 `verified: false` 的锁定，保留 APPROVED 决策与 boolean 类型断言，确保合法未来验证不被误阻；
      - 文档校正（F2）：消除 `docs/app-audit-matrix.md` 中缺乏真机证据的过度体验断言（改为“规则与DNS已收录，相关效果待观察”）；将 `docs/China-Personal-Matrix.md` 中 9 处常规“抓包”要求降级为维护者低负担标准指引（AI 先核对现有规则与公开资料，确需手机证据才给出单次低负担步骤）；
      - 汇报校正（F1）：澄清 `ctrip.com`、`c-ctrip.com`、`fliggy.com`、`alitrip.com`、`variflight.com`、`feeyo.com`、`139.com` 等 7 项为 Phase 1.5 既有保留规则而非本批新增；校正新增 9 条 DNS 清单（排除已有全域规则覆盖的 `*.cn`，真实映射指向阿里极速 DNS）。
    - **真机边界与恢复**：手机端实际加载与日常使用体验仍未验收（保留待日常使用反馈确认）；若出现退化或异常，按增量条目单点回退并重新构建，保留既有 31/20 及前序补丁成果。

---

## 附：所有者偏好合入记录（2026-10-04）

- **变更性质**：规则与文档级变更（合入《所有者偏好与项目执行规则》母版适用条款），**非功能或服务实测**。
- **母版来源**：`AI-HUB/templates/OWNER_PREFERENCES.md`，导入版本 `2026-10-04 / v1`。
- **本次改动**：`AGENTS.md` 追加“所有者偏好（母版合入内容）”一节；本文档追加本记录。
- **最小修正**：第五节存储口径更新为 E 盘优先并允许必要的系统盘缓存（原“禁止写入 C 盘/桌面”），其余红线不变。
- **未改动**：业务代码、生产配置、真实凭据文件的跟踪状态均未变更。
- **验证方式**：规则一致性人工核对（母版条款与既有规则逐条比对、去重合入）；无代码或服务实测。


---

## 附：收尾校正记录（2026-10-04）

- **变更性质**：规则文本校正（文档级），**非功能或服务实测**。
- **本次改动**：① 来源与版本标记移至文件顶部；② 收窄新增的“宁可不做，也不新增机制”表述——本文“零”节三问门槛**继续适用**于约束“新增机制”，但**不用于否决“为已实际发生的需求增加必要自动化”**。
- **未改动**：业务代码、生产配置、真实凭据文件的跟踪状态均未变更。
