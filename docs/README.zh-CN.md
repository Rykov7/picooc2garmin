<div align="center">

# 🔄 picooc2garmin

**把 PICOOC 体脂秤和血压计的数据同步到 Garmin Connect。**
在 PICOOC 应用中把数据导出到邮箱，几分钟后体重和血压记录就会出现在 Garmin Connect 中，并尽可能完整地包含 Garmin 能保存的所有指标。体重和血压需要分别导出，但每次导出都包含全部历史，所以想多久导出一次都可以。

[![Docker image](https://github.com/Rykov7/picooc2garmin/actions/workflows/docker.yml/badge.svg)](https://github.com/Rykov7/picooc2garmin/actions/workflows/docker.yml)
[![ghcr.io](https://img.shields.io/badge/ghcr.io-picooc2garmin-2496ED?logo=docker&logoColor=white)](https://github.com/Rykov7/picooc2garmin/pkgs/container/picooc2garmin)
![Python](https://img.shields.io/badge/python-3.14-3776AB?logo=python&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](../LICENSE)

[English](../README.md) · [Русский](README.ru.md) · **中文**

</div>

---

## 目录

- [功能](#功能)
- [需要准备什么](#需要准备什么)
- [如何同步](#如何同步)
- [安装](#安装)
  - [Portainer](#portainer)
  - [Docker Compose](#docker-compose)
  - [登录 Garmin](#登录-garmin)
- [配置](#配置)
- [通知](#通知)
  - [Telegram 代理](#telegram-代理)
- [须知](#须知)
- [Health Connect](#health-connect)
- [在 Windows 上本地运行](#在-windows-上本地运行)
- [工具](#工具)

## 功能

PICOOC 没有与 Garmin 的集成，但可以把数据导出发送到你的邮箱。
本机器人读取这些邮件，只把 Garmin Connect 中还没有的测量记录上传过去。

<p align="center">📱 <b>PICOOC</b> 应用 → 📬 邮箱 → 🤖 <b>picooc2garmin</b> → ⌚ <b>Garmin Connect</b></p>

| | 同步到 Garmin 的内容 |
|---|---|
| ⚖️ **体重** | 体重、体脂率、水分率、骨量、BMI、内脏脂肪¹、去脂体重（写入肌肉量字段）¹ |
| 🩺 **血压** | 收缩压、舒张压、脉搏 |

¹ 可以关闭，见[须知](#须知)

## 需要准备什么

这是一个服务器端工具：机器人持续运行，自己检查邮箱。

1. **PICOOC 体脂秤或血压计**，以及 PICOOC 应用的账号。
2. **Garmin Connect 账号。**
3. **一台全天运行、装有 Docker 的服务器**：VPS 或家用服务器。镜像支持 amd64 和 arm64。不需要开放入站端口，也不需要域名——机器人只会主动连接邮箱、Garmin 和 Telegram。
4. **支持 IMAP 的邮箱**和应用专用密码。它必须是你 PICOOC 账号的邮箱——导出邮件会发到这里。最好单独使用一个邮箱：机器人会把 PICOOC 的邮件标记为已读，并删除旧的导出邮件。
5. **Telegram 机器人**——可选，用于[通知](#通知)。

没有服务器？同样的同步可以在电脑上手动运行——见[在 Windows 上本地运行](#在-windows-上本地运行)。

## 如何同步

<img src="picooc-export.gif" alt="PICOOC 导出演示" width="260" align="right">

以下步骤适用于 PICOOC 国际版应用（界面语言不同，菜单名称也会不同）：

1. 打开 **Me（我的）** 标签 → **Health Data Settings（健康数据设置）**。
2. 点击 **Body Data（身体数据，即体重）** 或 **Blood Pressure Data（血压数据）**。
3. 确认显示的是你的邮箱，勾选**责任声明**复选框，然后点击 **Confirm（确认）**。

完成。几分钟后，新的测量记录就会出现在 Garmin Connect 中。
体重和血压需要分别导出——需要哪个就对哪个重复上述步骤。

<br clear="right">

### 多久导出一次

想多久导出一次都可以——没有固定的时间表。每次导出都包含全部历史，所以漏掉一次也不会丢数据：下一次会全部补上。

这正是它与在 Garmin 中手动录入的区别：手动录入时，每一条记录都要重新打开应用、填写一次表单。而这里只需导出一次——无论是一次新的称重，还是好几年的历史。

如果需要一个参考：

- 🩺 **血压**——大约**每月一次**就够了。Garmin 不会把血压用于任何分析，它只是一份记录。
- ⚖️ **体重**——每月一次，或在体重明显变化后导出，让 Garmin 中的图表和体脂率（会影响健身年龄）保持最新。

## 安装

### Portainer

**推荐方式：** 开启 polling 后，每次有新提交 Portainer 都会自动更新机器人。以下步骤适用于 Portainer 2.45 社区版（Community Edition）——全部功能在免费版中都可用。

**1. 源（只需一次）。** 不能直接在 stack 中填写仓库地址，需要先创建一个源：

1. **Stacks → Add stack → Repository → Create new source**。
2. **Source name**：`picooc2garmin`。
3. **Repository URL**：`https://github.com/Rykov7/picooc2garmin`。
4. **Authentication**——关闭（默认是开启的，而本仓库是公开的）。**Skip TLS verification** 保持不变。
5. **Enable polling**——开启并设置 **Fetch interval**，例如 `1h`（格式：`300s`、`5m`、`1h30m`、`7d`）。这样 Portainer 会自动更新 stack。
6. 点击右下角的 **Continue**，在 **Access control** 步骤中点击 **Create**。该源会出现在 **GitOps Sources** 中，状态为 **Healthy**。

**2. Stack。**

1. **Stacks → Add stack → Repository**，在 **Source** 中选择 `picooc2garmin`。
2. **Repository reference**：`refs/heads/main`，**Compose path**：`compose.yaml`。不需要 Webhook。
3. **Environment variables → Advanced mode**：粘贴 [`.env.example`](../.env.example) 的内容——所有变量都会填入默认值。填写 `IMAP_USER` 和 `IMAP_PASSWORD`（见[配置](#配置)），不需要的行可以删除。
4. 点击 **Deploy the stack**，然后[登录 Garmin](#登录-garmin)。

**更新。** 开启 polling 后，Portainer 会发现新的提交并重新部署 stack，而 `compose.yaml` 中的 `pull_policy: always` 会让它拉取最新镜像——不需要 Portainer 的付费选项 *Re-pull image*。手动更新：**Pull and redeploy**。

- 删除 stack 时其卷会保留（已验证），所以 Garmin 会话不会丢失。**同名**的新 stack 会接管旧的 `<stack>_garmin_tokens` 卷——无需重新登录。
- 重命名或迁移 stack 后，Portainer 可能将其显示为 **Inactive**，点击 Start 会提示该 stack“already running”。重启 Portainer 无效，**Pull and redeploy** 可以解决。

如果 Portainer 无法访问 GitHub，可以选择 **Web editor** 代替 **Repository**，粘贴 [`compose.yaml`](../compose.yaml) 的内容。

### Docker Compose

```sh
curl -O https://raw.githubusercontent.com/Rykov7/picooc2garmin/main/compose.yaml
curl -o .env https://raw.githubusercontent.com/Rykov7/picooc2garmin/main/.env.example
nano .env   # 填写 IMAP_USER 和 IMAP_PASSWORD
docker compose up -d
```

更新：`docker compose pull && docker compose up -d`。

### 登录 Garmin

首次启动后执行一次：

```sh
docker exec -it picooc2garmin signin
```

（在 Portainer 中：容器 → **Console** → `/bin/sh` → `signin`）

输入 Garmin 的邮箱、密码，以及 Garmin 发到你邮箱的验证码。
验证码第一次经常收不到：在空行上按 **Enter** 即可重新请求。也可以在浏览器的无痕窗口中登录 connect.garmin.com 来获取验证码——那个验证码在这里同样有效。
密码不会被保存——只保存会话令牌，存放在 `garmin_tokens` 卷中。如果会话失效，机器人会通知你；再次运行 `signin`，机器人会自动使用新的会话。

## 配置

| 变量 | 必填 | 说明 |
|---|:---:|---|
| `IMAP_USER` | ✅ | 接收导出邮件的邮箱 |
| `IMAP_PASSWORD` | ✅ | 该邮箱的应用专用密码（不是主密码） |
| `PICOOC_FROM` | | PICOOC 邮件的发件人，默认 `service_int@picooc.com`。多个地址用英文逗号分隔 |
| `IMAP_HOST` | | IMAP 服务器（TLS，端口 993；会验证服务器证书），默认 `imap.mail.ru`（`imap.gmail.com`、`imap.qq.com`、`imap.163.com` 等） |
| `POLL_SECONDS` | | 检查邮箱的间隔（秒），默认 `300` |
| `TZ` | | 日志和血压时间所用的时区，默认 `Europe/Moscow`（中国用户填 `Asia/Shanghai`）。可填任何 [tz 数据库名称](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones#List)（复制 *TZ identifier* 列中的值） |
| `UPLOAD_LEAN_MASS` | | 把去脂体重写入 Garmin 的“骨骼肌量”，默认 `true`。为什么这个字段不完全对应——见[须知](#须知) |
| `UPLOAD_VISCERAL_FAT` | | 上传内脏脂肪（使用 PICOOC 的刻度，而非 Garmin 的），默认 `true` |
| `KEEP_EMAILS` | | 每种类型（体重 / 血压）保留多少封已处理的导出邮件，更早的会被删除。默认 `10`，`0` 表示全部保留 |

## 通知

可选：通过**你自己的** Telegram 机器人接收提醒。

1. 通过 [@BotFather](https://t.me/BotFather)（`/newbot`）创建机器人并复制它的令牌。
2. 在 Telegram 中打开你的机器人并发送 `/start`——机器人只能给启动过它的人发消息。
3. 设置以下变量并重新部署：

| 变量 | 默认值 | 说明 |
|---|:---:|---|
| `TELEGRAM_BOT_TOKEN` | — | BotFather 提供的机器人令牌 |
| `TELEGRAM_CHAT` | — | 你的 `@username` 或数字 chat id |
| `TELEGRAM_API_URL` | `api.telegram.org` | Bot API 域名（会自动加上 `https://`；不接受 `http://`，以免令牌以明文传输）。如果服务器无法访问 Telegram，可以填你自己的反向代理——见 [Telegram 代理](#telegram-代理) |
| `NOTIFY_GARMIN_AUTH` | `true` | Garmin 会话过期——消息中包含重新登录的命令 |
| `NOTIFY_ERRORS` | `true` | 邮箱无法访问，或某封导出邮件处理失败 |
| `NOTIFY_WEIGHT` | `false` | 已上传新的体重记录（日期、体重、体脂率） |
| `NOTIFY_BP` | `false` | 已上传新的血压记录 |
| `NOTIFY_STARTUP` | `false` | 每次启动：版本（提交和日期）、邮箱、Garmin 和 Telegram 的状态、检查间隔、已开启的通知 |
| `NOTIFY_UPDATE` | `true` | 机器人以**新版本**启动（例如每晚依赖更新后）：旧版本 → 新版本、变更内容，以及相同的状态摘要 |

启动日志会显示 Telegram 是否已连接以及开启了哪些通知。
Garmin 会话每天检查一次，所以在你需要之前就能得知登录已过期。
Telegram 本身每小时检查一次：如果无法访问，日志中会以红色提示，通知会进入队列，恢复连接后再发送。

### Telegram 代理

当运行机器人的服务器无法访问 Telegram 时需要它（例如位于俄罗斯的服务器就会这样）。此时机器人会在日志中以红色提示通知无法送达。

**检查。** 在机器人所在的服务器上：

```sh
curl -s -m 10 https://api.telegram.org/bot<TOKEN>/getMe; echo
```

如果返回 `{"ok":true,...}`，说明 Telegram 可以访问，不需要代理。如果命令没有输出或报错，就需要代理。

**需要准备。** 第二台服务器，在它上面执行同一条命令能返回 `{"ok":true,...}`，并已安装 nginx 和 certbot；以及一个指向这台服务器的域名或子域名（下文用 `tg.example.com`）。

**配置。** 在第二台服务器上：

1. 把下面这段加入 nginx 配置，换成你自己的域名和机器人服务器的 IP：

   ```nginx
   server {
       server_name tg.example.com;
       access_log off;                      # 机器人令牌是 URL 的一部分

       location / {
           allow 203.0.113.10;              # 你的机器人服务器的 IP
           deny all;
           proxy_pass https://api.telegram.org;
           proxy_ssl_server_name on;
           proxy_set_header Host api.telegram.org;
           proxy_http_version 1.1;
           proxy_set_header Connection "";
       }
   }
   ```

2. 检查配置并申请证书——certbot 会自动为这段配置加上 HTTPS：

   ```sh
   nginx -t && systemctl reload nginx
   certbot --nginx -d tg.example.com
   ```

3. 在机器人所在的服务器上检查代理是否响应：

   ```sh
   curl -s -m 10 https://tg.example.com/bot<TOKEN>/getMe; echo
   ```

   应该返回 `{"ok":true,...}`。

4. 给机器人设置 `TELEGRAM_API_URL=tg.example.com` 并重新部署 stack。日志启动摘要中的 Telegram 一行会变成绿色，并注明经由 tg.example.com。

**这几行的作用。** 机器人令牌是请求地址的一部分，所以关闭了访问日志（`access_log off`），否则令牌会留在 nginx 日志里。`allow` / `deny all` 只允许你的机器人服务器使用代理；没有它们，任何人都能使用。

## 须知

- ✅ **Garmin 中的数据不会被删除或覆盖**——只会添加缺少的测量记录（按时间匹配，误差 ±2 分钟）。
- 🗑️ **删除操作不会同步。** 如果在 PICOOC 中删除了一条错误的记录，它仍会留在 Garmin 中。而如果只在 Garmin 中删除，机器人会在下一次导出时重新上传它——对机器人来说这是一条缺失的记录。要彻底删除一条记录：
  1. 在 PICOOC 应用中删除它；
  2. 在 Garmin Connect 中手动删除——打开那条体重或血压记录（网页版：*Health Stats → Weight* 或 *Blood Pressure*，菜单名称随界面语言而变）并删除。

  [工具](#工具)中的脚本不适合这种情况：它们会删除导出时间范围内的全部记录，而不是单条。
- 📬 处理过的邮件会被标记为已读；每种类型保留最近 `KEEP_EMAILS` 封导出邮件，更早的会被删除（每次导出都包含全部历史）。如果处理失败，邮件会保持**未读**，详情见容器日志。机器人会每小时自动重试一次；如果问题出在 Garmin 登录，重新登录后会立即重试。同一个错误只报告一次。
- 🔐 **机器人信任发件人地址，而发件人地址可以伪造**。知道你邮箱地址的人可以发来一封“来自 PICOOC”的邮件，里面是编造的测量数据，它们会被上传到 Garmin。已有的记录无法通过这种方式删除或修改。这也是为导出单独使用一个邮箱、并且不公开其地址的又一个理由。
- 📝 日志很安静：启动时显示一份摘要（邮箱、Garmin 账号、最新数据），之后只记录上传的测量和错误。
- 🕗 PICOOC 导出的**体重**时间是 UTC+8，**血压**时间是手机本地时间——两者都会被换算成真实时间。
- 📱 **内脏脂肪只在 Garmin Connect 网页版中显示**，手机应用中看不到。手机应用只显示 Garmin 自家体脂秤测量的指标。Index S2 不测内脏脂肪，所以应用中没有对应的页面，尽管 Garmin 保存了这个值，网页版也会显示。Garmin 自家体脂秤上传六项指标：体重、BMI、体脂率、骨骼肌量、骨量和水分率。内脏脂肪是本机器人额外提供的。

  <details>
  <summary>Garmin 的内脏脂肪字段从何而来，以及为什么刻度不同</summary>

  - 这个字段来自 **Tanita BC-1000** 体脂秤（约 2010 年）。它通过 ANT+ 把数据发送到 Forerunner 手表，再同步到 Garmin Connect：体重、体脂和水分显示在手表上，另外六项指标——内脏脂肪、肌肉量、代谢年龄等——保存在 Garmin Connect 中。这就是为什么 Garmin 的数据格式中有些字段是它自家 Index 体脂秤并不测量的。
  - **内脏脂肪使用的是 Tanita 的刻度：** 1 到 59，1–12 为健康，12 以上为过多。PICOOC 使用自己的刻度：从应用中的评价来看，6 及以下为正常，7–10 为“需要注意”，11 及以上为“需要特别注意”。同一个数字在 Garmin 和 PICOOC 中的含义可能不同：按 PICOOC 的标准，7–9 已经值得关注，按 Tanita 的标准仍属健康。机器人原样上传 PICOOC 的数值，不做换算——没有人公布过两种刻度之间的准确对应关系。其他厂商又有各自的刻度——例如 Withings 使用 0 到 20。
  - **“肌肉量”的含义也变过。** 对 Tanita 来说，它是包括肌肉中水分在内的全部肌肉量，接近去脂体重。Garmin Index S2 则在同一字段中写入骨骼肌量。这个字段没有唯一“正确”的值，所以机器人默认沿用 Tanita 和 PICOOC 的做法（去脂体重），设置 `UPLOAD_LEAN_MASS=false` 则留空。
  - **更换体脂秤时图表出现跳变是正常的。** 每个厂商都用自己的公式计算身体成分，所以在更换的那天，体脂、水分、骨量和内脏脂肪的图表都会出现偏移。这不是错误，而是计算方法的变化，就像任何统计数据在统计方法改变后一样。应该比较同一时期内的趋势，而不是更换前后的绝对数值。

  </details>
- 🫀 **内脏脂肪使用 PICOOC 的刻度，而不是 Garmin 的**（`UPLOAD_VISCERAL_FAT`，默认开启）。Garmin 的帮助说明描述的是 Tanita 的刻度（1–59，1–12 为健康），但该字段中存的是 PICOOC 的指数——那些说明并不适用。请参考 PICOOC 的评价：

  | PICOOC 指数 | PICOOC 应用中的评价 |
  |---|---|
  | 6 及以下 | 正常 |
  | 7–10 | 需要注意 |
  | 11 及以上 | 需要特别注意 |

  PICOOC 没有公布这些阈值——它们来自应用对 2020–2026 年间多次称重的评价，10 和 11 之间的界限尚未确认。如果这个字段在 Garmin 中只会让你困惑，可以关闭它：`UPLOAD_VISCERAL_FAT=false`。
- 💪 **Garmin 的“骨骼肌量”中写入的是去脂体重**（`UPLOAD_LEAN_MASS`，默认开启）。去脂体重 = 体重 − 脂肪，与 PICOOC 自己写入 Health Connect 的数值相同。
  - *两者的区别。*
    - **骨骼肌**只包括附着在骨骼上的肌肉——用来运动、通过训练会增长的那部分。心肌和内脏的平滑肌不包括在内。男性通常占体重的 35–45%，女性更低。
    - **去脂体重**是除脂肪以外的一切：骨骼肌、心脏和其他器官、骨骼、血液和组织水分。通常占体重的 70–85%。

    体重 75.7 kg、体脂 22% 时，去脂体重为 59.0 kg，而 PICOOC 给出的同一人的骨骼肌量约为 32.7 kg。
  - *Garmin 中这个字段的含义变过。* 在 Tanita 体脂秤时代（ANT+，约 2010 年），这里存的是 Tanita 的“肌肉量”，数值接近去脂体重——例如体重 64.8 kg 时为 57.7 kg。如今的 Garmin Index S2 在这里写入骨骼肌量，并把字段标为“骨骼肌量”，约占体重的 38%。
  - *为什么我们仍然上传它。* PICOOC 的导出中没有骨骼肌量，而 Garmin 也没有其他与肌肉相关的字段。其他工具也是这么做的——例如 Extra Health Garmin 会把 Health Connect 中的去脂体重写入这里。最重要的是，图表能反映趋势：去脂体重是在增加还是在减少。
  - *需要注意什么。* 关注趋势，而不是拿绝对数值去对比骨骼肌的标准。如果你换成能测量真正骨骼肌的体脂秤，图表会下降将近一半——这是数值含义的变化，不是肌肉流失。希望这个字段保持“干净”？设置 `UPLOAD_LEAN_MASS=false`。

  <details>
  <summary>为什么我们不自己计算骨骼肌量</summary>

  我们尝试用导出中的数据推算骨骼肌量，并在 2020–2026 年间的 9 次称重（同一名男性）上与应用的数值对比：

  - 导出中的“肌肉率”恰好等于水分率 + 蛋白质率，没有例外。可见 PICOOC 的各项指标是相互推导出来的。
  - 骨骼肌量最能用水分、骨量和年龄来解释。即便如此，结果与应用的偏差仍可达约 0.15 个百分点（≈0.1 kg）。不考虑年龄时，公式在五年前的称重上偏差达 0.5 个百分点。
  - PICOOC 的计算几乎肯定还用到了身高、性别和准确年龄。基于一个人数据拟合出的公式，无法验证是否适用于女性、儿童或体型不同的人。

  所以这个想法暂时搁置：宁可字段留空，也不要放一个我们无法担保的数字。有一点是确定的：骨骼肌量远小于去脂体重（上例中约 33 kg 对 59 kg）。

  </details>
- 🚫 **代谢年龄**不会上传：Garmin 网页版会把它显示成一个乱码般的数字。
- 🚫 **基础代谢率**（BMR）不会上传。PICOOC 会计算它，Garmin 的上传格式也接受这个字段，但并不保存。我们验证过：上传带有 BMR 的称重记录后再从 Garmin 读回——根本没有 BMR 字段，网页版和应用中都没有。Garmin 会悄悄丢弃这个值，所以上传它没有意义。
- ⚠️ 访问 Garmin 使用的是非官方库 [python-garminconnect](https://github.com/cyberjunky/python-garminconnect)。如果 Garmin 更改了登录方式，在该库更新之前机器人可能无法工作——它会在日志中报告，如已开启，也会通过 Telegram 通知。包括该库在内的依赖每晚都会检查更新，只有通过测试才会自动升级。修复会以新镜像发布：使用[推荐的 Portainer 安装方式](#portainer)时，所有安装都会自动更新，无需你做任何操作。

## Health Connect

新版 PICOOC 应用可以把测量数据写入 Android 的 **[Health Connect](https://play.google.com/store/apps/details?id=com.google.android.apps.healthdata)**。**本项目不需要它**——它基于邮件导出工作。

- Health Connect 是手机上的本地存储：数据留在手机里，没有云端或服务器 API。只有同一部手机上的 Android 应用能读取它，所以运行在服务器上的机器人无法访问。
- Health Connect 需要 Android 9 或更高版本以及 Google 服务。在 Android 14 及以上版本，它内置于系统中，从“设置”打开；在更早的版本中，它是一个没有独立窗口的单独应用，并且只有 Android 14 起才有云端备份。在没有 Google 服务的手机上（例如搭载 HarmonyOS 的华为手机或 microG），它功能受限或根本无法打开——这也包括大多数在中国大陆销售的手机。
- Garmin Connect 只会*写入* Health Connect，从不读取，所以它不会从那里获取 PICOOC 的数据。
- 如果想完全自动同步体重、无需点击导出，你需要在手机上安装一个读取 Health Connect 并上传到 Garmin 的 Android 应用，例如开源的 [Extra Health Garmin](https://github.com/zamotkin/extrahealthgarmin)（也支持血压）。如果两者同时使用，不要通过两条途径同步同样的数据，否则会出现重复记录。

### 与 Extra Health Garmin 和手动录入的对比

| | picooc2garmin | Extra Health Garmin | 在 Garmin 中手动录入 |
|---|---|---|---|
| 手机不参与同步 | ✅ 只需要 PICOOC 应用本身 | ❌ 应用一直在后台运行 | ✅ 可以在网页版录入 |
| 不消耗手机电量、内存和处理器 | ✅ | ❌ | ✅ |
| 没有 Google 服务的手机和 Android 9 以下版本 | ✅ 只要 PICOOC 应用能用就能用 | ❌ Health Connect 需要 Android 9+ 和 Google 服务 | ✅ |
| 速度 | ✅ 导出后 5 分钟内 | ❌ 约每 3 小时一次，或手动点按钮 | ✅ 录入后立即 |
| 无需你操作 | ❌ 需要在 PICOOC 中导出 | ✅ | ❌ 每次称重都要手动录入 |
| 不会输错 | ✅ | ✅ | ❌ 容易输错 |
| 体重 | ✅ | ✅ | ✅ |
| 体脂率 | ✅ | ✅ | ❌ |
| 去脂体重（写入肌肉量字段） | ✅ | ✅ | ❌ |
| 可关闭与 Garmin 含义不符的字段 | ✅ `UPLOAD_LEAN_MASS`、`UPLOAD_VISCERAL_FAT` | ✅ 通过 Health Connect 权限 | — |
| BMI | ✅ | ✅ | ❌ |
| 骨量 | ✅ | ❌ | ❌ |
| 水分率 | ✅ | ❌ | ❌ |
| 内脏脂肪 | ✅ | ❌ | ❌ |
| 血压 | ✅ | ✅ | ✅ |
| 错误提醒（包括 Garmin 登录失效） | ✅ Telegram | ✅ 手机通知 | — |
| 新数据通知 | ✅ Telegram | ❌ | ❌ |
| 其他体脂秤和血压计 | ❌ 仅限 PICOOC | ✅ | ✅ |
| 自动更新 | ✅ 通过 Portainer（[推荐方式](#portainer)） | ❌ 手动，从 GitHub 下载新版本 | — |
| 无需自建基础设施 | ❌ 需要服务器和邮箱 | ❌ 需要一部 Android 9+ 且有 Google 服务的手机 | ✅ |

当 Garmin 那边出问题时，自动更新最为重要。Garmin 没有用于上传体重的开放 API，所以两个工具都以同样的非官方方式登录 Garmin Connect——也就是 [python-garminconnect](https://github.com/cyberjunky/python-garminconnect) 库的方式（Extra Health Garmin 用 Kotlin 重新实现了同一协议）。如果 Garmin 更改登录方式，两者都会失效。区别在于：

- **picooc2garmin** 直接使用该库：我们采用其庞大社区的修复，发布新镜像，通过 Portainer 安装的用户会自动获得更新。
- **Extra Health Garmin** 需要自己把修复移植到 Kotlin，而每个用户都得自己发现故障、弄清原因，再从 GitHub 手动下载新版本。

手动录入看起来最简单，但实际上步骤最多：打开 Garmin Connect，找到体重，输入数字、日期和时间——每次称重后都要来一遍。从 PICOOC 导出每月只需点几下，而且能一次带过全部历史，不会输错。

Extra Health Garmin 只能获取 PICOOC 写入 Health Connect 的数据，身体成分方面只有体重、体脂率和去脂体重。两个工具都把去脂体重写入 Garmin 的肌肉量字段（原因见[须知](#须知)）。

如果你希望手机不必承担服务器就能完成的后台工作，本机器人对手机来说是更轻量的选择。

## 在 Windows 上本地运行

没有服务器？同样的同步可以在导出的文件上手动运行——见 [`windows/`](../windows/README.zh-CN.md)。

## 工具

`delete-weight` 和 `delete-bp` 命令用于重做 Garmin 中的历史数据——例如在新增字段后重新上传。它们会**删除数据**——请谨慎使用。机器人本身从不删除 Garmin 中的任何数据，这些命令只在你手动运行时执行。

命令已经包含在容器中，在任何目录下都能运行。在 Portainer 中：容器 → **Console** → `/bin/sh`。在服务器上：`docker exec -it picooc2garmin delete-weight`。

| 命令 | 删除什么 |
|---|---|
| `delete-weight` | 体重导出中第一天到最后一天之间 Garmin 里的**全部**体重记录 |
| `delete-bp` | 血压导出中第一天到最后一天之间 Garmin 里的**全部**血压记录 |

重新上传全部体重数据：

```sh
delete-weight                      # 1. 查看将要删除的内容
delete-weight --apply --reupload   # 2. 删除，并让机器人重新上传全部数据
```

- **时间范围从哪里来。** 不需要传文件：命令会在邮箱中找到最新一封带有相应导出的 PICOOC 邮件（包括已读邮件），并从中取得时间范围。每次 PICOOC 导出都包含全部历史，所以它覆盖所有年份。如果邮箱里没有这样的邮件，请先在应用中导出。
- **不加 `--apply`** 时，命令只显示将要删除的内容。
- **`--reupload`** 会在删除后把这封邮件标记为未读，机器人在下一次检查邮箱时会从中重新上传全部数据。不加这个参数，数据会保持删除状态，直到你再次导出。
- 该时间范围内的**一切**都会被删除：机器人上传的记录、**手动录入的记录**以及其他设备的测量。如果你以前手动录入过体重，这些也会被删除。
- 删除六年的历史大约需要 20 分钟。**命令运行期间不要在 PICOOC 中导出：** 机器人对每封邮件只处理一次，只会恢复已经删除的那些天，而命令随后会删掉其余的。如果已经发生，等删除结束后再导出一次——机器人会补上缺少的记录，不会重复。
- 更换体脂秤时无需删除任何东西：新的测量会接着历史继续记录。

没有服务器时，在 Windows 上（环境配置见 [`windows/`](../windows/README.zh-CN.md)），同样的命令接受导出文件：

```bat
.venv\Scripts\delete-weight.exe "%USERPROFILE%\Downloads\Health data file.xlsx" --apply
windows\upload.bat "%USERPROFILE%\Downloads\Health data file.xlsx"
```
