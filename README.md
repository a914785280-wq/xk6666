# 小爱语音联动电视播放 · Voice Director v16

> 说一句「我想看 XX」，自动识别片名 → 解析版本 → 抓取并核对播放源 → 挑一个电视能流畅解码的源 → 推送到电视播放。电影单播，电视剧逐集连播，播放中换片会及时抢占切换。

这是一个跑在 **NAS / 家用服务器** 上的常驻脚本，配合 **Home Assistant** 读取小爱同学的语音识别结果，用 **ADB 控制电视上的 VLC** 完成播放。适合想让家里老人小孩用语音看电视、又不想被 complicated 播放器界面困扰的场景。

---

## 功能特性（v16）

| 能力 | 说明 |
|---|---|
| 语音驱动 | 从 HA 的小爱对话传感器读取语音文本，支持 history 补漏、时间戳持久化（重启不吞语音） |
| 通用语义解析 | 基于百家姓 + 版本标记词识别**任意演员名**（不依赖写死名单），支持序数（第一部/第二季）、残缺语音识别 |
| 口语年份更正 | 「八六版水浒传」→ 联网/权威库核对 → 按 1998 央视版搜索，避免年份口误 |
| 版本硬约束 | 点名「第一部/某版」时，不符候选直接排除（准入制），不再靠打分软降权 |
| 采集站动态更新 | 定时探测采集站可用性，自动剔除失效站，热加载，无需重启 |
| 电视友好选源 | 竖屏短视频过滤、清晰度/码率评分、**可解码优先**（1080P/720P 优先，4K 降权保底） |
| 连播与抢占 | 电视剧生成 m3u 播放列表让 VLC 原生连播；新语音到达立即抢占切换；重复播放从头开始 |

## 系统架构

```
小爱音箱语音 → 米家 → Home Assistant 对话传感器
                              │ (读取 content 属性)
                              ▼
                    voice_director_fn.py (watch 常驻)
        识别 → 版本更正 → 采集站搜索 → 源预检 → 评分选源
                              │
                    ┌─────────┴─────────┐
                    ▼                   ▼
            采集站 API(自动更新)    HA / 本地 m3u 播放列表
                              │
                              ▼
                    ADB → 电视 VLC → 播放/连播
```

## 目录结构

```
xiaoai-voice-director/
├── README.md                 # 本文件
├── voice_director_fn.py      # 主程序（常驻 watch + 一次性 once + 调试 parse）
├── voice_apis_update.py      # 采集站自动探测与更新
├── regression_parse.py       # 回归测试：语义解析层
├── regression_source.py      # 回归测试：选源层（真实调采集站，不推电视）
├── config.example.env        # 环境变量配置样例
├── systemd/                  # systemd user 服务与定时器模板
│   ├── voice-director.service
│   ├── voice-apis-update.service
│   └── voice-apis-update.timer
└── docs/
    ├── 部署说明.md
    ├── 使用说明.md
    └── 架构与原理.md
```

## 快速开始

见 [`docs/部署说明.md`](docs/部署说明.md)。核心三步：

1. 在 NAS 上装好 Home Assistant、ADB、VLC，生成本地 HA 长效令牌文件 `~/.ha_admin.json`。
2. 改 `config.example.env` 里的地址为你自己的环境，设为环境变量或 systemd `EnvironmentFile`。
3. 用 `systemd/` 下的模板安装两个服务（主程序常驻 + 采集站定时更新），`systemctl --user enable --now` 即可。

改任何代码后，**先跑两个回归测试全绿再部署**：

```bash
python3 regression_parse.py voice_director_fn.py
python3 regression_source.py voice_director_fn.py
```

## 合规与免责声明

- 本项目**仅供个人学习与技术研究**，请使用你有权访问的影视资源和采集站。
- 脚本不包含任何影视内容，仅做"搜索 + 播放控制"的自动化编排；请选择合法合规的片源。
- 请遵守所在国家/地区的法律法规；因使用本项目产生的任何纠纷由使用者自行承担。
- 代码中不含任何硬编码密钥、账号或密码；HA 令牌、采集站配置均为运行时本地读取。

## License

MIT License — 可自由使用、修改、分发，保留署名即可。
