# 公网入口：稳定地址还缺什么（逐条实测）

写于 2026-11-30（第 200 轮之后的新一段，round 3）。目标第 3 条要求把入口从免费档升级为稳定地址，**要么自有域名、
要么开放 443，逐条实测**。这份文件是那次"逐条"的结果。

复现：`sudo python3 tools/access_paths.py`

## 一、本机这一侧：没有挡

| 项 | 实测 |
| --- | --- |
| `INPUT` 策略 | **ACCEPT** |
| `ufw` | inactive |
| `YJ-FIREWALL-INPUT`（腾讯 agent 管理） | **ACCEPT 0 条**；**REJECT(22) 526 条** |
| 对外监听 | `0.0.0.0:22`、`[::]:22`、`*:9787`、`*:9788`；**443/80 都没有监听** |
| 已装二进制 | `cloudflared`、`caddy` |

两个结论：

1. **443 不是被本机挡住的。** 那条链里一条 ACCEPT 都没有，全是针对 **22 端口**、针对**特定来源 IP** 的 REJECT——
   那是腾讯对 SSH 爆破的自动封禁（526 条，说明这台机器一直在被扫）。所以"开 443"**不需要改本机防火墙**，
   改的是云控制台。
2. **这不是"规则为空"，是"规则只做封禁"。** 工具最初以服务用户运行时 `iptables` 读不到，把「读不到」打印成
   「ACCEPT 0 条」，读起来像是"防火墙是空的"——未知与零不是同一个答案，已改为如实显示"读不到（需要 root）"。

## 二、四条可用路径

| 路径 | 判定 | 需要什么 | 谁来做 | 门禁还在吗 |
| --- | --- | --- | --- | --- |
| **开放 443 + 本机 TLS** | `needs-console` | 云控制台放行 TCP 443（一次点击） | **你**（控制台）+ 我（caddy 配证书） | 是，门禁在应用层 |
| ngrok 免费静态域名 | `needs-binary+token` | 装 ngrok + 一个免费 authtoken | 我装 + **你**给 token | 是 |
| Cloudflare 命名隧道 + 域名 | `needs-domain` | 一个域名 + Cloudflare 账号 token | **你**买域名/给 token | 是 |
| Tailscale Funnel（`*.ts.net`） | `needs-binary+token` | 装 tailscale + 免费 tailnet 登录 | 我装 + **你**登录 | 是 |
| 免费中转（现状） | `in-use` | 无 | — | 是，但**地址会轮换、旧地址 502** |

**为什么都保留门禁**：隧道与端口只改变传输路径。口令门禁（HTTP Basic，用户 `alpha`）与只读约束（只接受
GET/HEAD，数据库以 `mode=ro` 打开）都在应用层，不随入口变化——这一点在第 200 轮收尾时实测过：无凭据 401、
`POST/PUT/DELETE/PATCH` 全 405、`attempt to write a readonly database`。

## 三、我建议的顺序

1. **首选：控制台放行 443。** 它不需要域名、不需要第三方账号、不引入新的可用性依赖，而且本机已经装了 `caddy`
   ——放行之后我起一个带证书（Let's Encrypt）的 443 监听，反代到 `127.0.0.1:8791`，入口就从"免费中转"变成
   自有地址。**唯一前置动作在你那边：Lighthouse 控制台 → 防火墙 → 放行 TCP 443。**
2. 备选：一个 ngrok authtoken（免费档给一个固定子域），我不需要域名也不需要控制台。
3. 需要"看起来像公司域名"再考虑自有域名 + Cloudflare 命名隧道。

## 四、我不能自己完成的部分（说清楚，不含糊）

- **控制台放行 443**：需要腾讯云账号权限，我没有该控制台的凭据。
- **任何 token / 域名**：都需要一个账号，账号背后是人。
- **外部可达性的最终确认**：第 3 轮试了两个第三方探测服务（`r.jina.ai`、`api.codetabs.com`），
  **两者都不可信**——codetabs 对**已知开放的 22 端口**也回 522，jina 连导航都失败。所以"443 从公网是否可达"
  这一条只能等放行后用真实浏览器/`curl` 从你的网络验证，不能靠这些探针下结论。

## 五、当前入口（在拿到任何一条之前）

```
localhost.run   https://<随机>.app.lhr.life         中国境内可达（2026-11-24 实测 401/0.67s）
cloudflare      https://<随机>.trycloudflare.com    海外可达，中国境内不可达
```

两条都在 `/sources` 的「公网入口」里并列，各自标注**从哪个网络验证过**；地址写在
`data/radar/public_url.txt` 与 `cloudflare_url.txt`。

## 六、复现命令

```
sudo python3 tools/access_paths.py           # 表格
sudo python3 tools/access_paths.py --json    # 机器可读（含本机实测段）
```
