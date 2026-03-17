# Duolingo Android Screen Mirror — Requirements

## 项目目标

构建一个本地原型，将 Android 手机上的 Duolingo 画面采集到本地 Web UI，并支持从网页反向点击控制手机。验证"采集—显示—回传"链路的可行性，为后续 OCR + LLM 自动答题打基础。

## MVP 范围（Phase 1）

| 包含 | 不包含 |
|------|--------|
| 通过 `adb` 连接 Android 真机 | iPhone 支持 |
| 周期截图采集手机画面 | OCR 文字识别 |
| Web UI 显示最新帧（HTTP 轮询） | LLM 答题生成 |
| 网页点击 → 手机 tap 回传（HTTP POST） | 自动答题 / 自动提交 |
| 列出所有 display，用户可选择 | WebSocket 推流 |
| 主 display 的预览 + 点击控制 | 视频流 / scrcpy 集成 |
| 副 display 的预览（尽力支持点击） | 多设备同时连接 |
| 截图数据校验（防 warning 污染） | |

## 非目标

- 不做生产级部署，只在本地跑
- 不追求高帧率，能看清画面即可（2-5 fps 足够）
- 不做用户登录、权限管理
- 不做 CI/CD
- Phase 1 不用 WebSocket，全部走 HTTP

## 用户流程

```
1. 手机 USB 连接 Mac，确认 adb devices 可见
2. 启动后端服务（一条命令）
3. 浏览器打开 http://localhost:5173（前端开发服务器，自动代理 /api 到后端 8000）
4. Web UI 自动列出可用 display，用户选择目标 display
   （开发阶段前端跑在 http://localhost:5173，通过 proxy 转发 /api 到后端 8000）
5. 画面开始周期刷新（看到手机屏幕）
6. 用户在 Web UI 上点击某个位置
7. 手机收到对应坐标的 tap 事件
8. 画面刷新，确认点击生效
```

## 功能需求

### F1: 设备检测
- 调用 `adb devices`，检测是否有已授权设备
- 无设备时返回明确错误信息
- 只支持单设备连接（多设备场景暂不处理）

### F2: Display 列举
- 调用 `adb shell dumpsys SurfaceFlinger --display-id` 获取所有 display
- 返回 display 列表（ID + 可读名称 + 是否 active）给前端
- 列表排序：active display 排在最前面
- 如果只有一个 display，自动选中
- 默认选中第一个 active display；如果拿不到 active 信息，退回到列表第一个

### F3: 截图采集
- 使用 `adb exec-out screencap -p -d <display_id>` 抓取 PNG
- 后端在收到前端请求时执行截图（不做后台定时循环）
- **截图校验**：验证返回数据以 PNG magic bytes (`\x89PNG\r\n\x1a\n`) 开头
- 如果 `screencap` 的 stdout 中混入了 warning 文本，需要跳过 warning 行，只保留 PNG 数据
- 校验失败时返回明确错误，不把垃圾数据送给前端

### F4: Web UI 显示
- 前端用 `setInterval` 轮询 `GET /api/devices/{id}/screenshot` 获取最新帧
- 轮询间隔默认 500ms（前端可调）
- 保持手机原始宽高比
- 显示连接状态（已连接 / 未连接 / 错误）

### F5: 点击回传
- 用户点击 Web UI 上的截图区域
- 前端将点击坐标按比例映射到设备分辨率
- 通过 `POST /api/devices/{id}/tap` 发送坐标
- 后端调用 `adb shell input tap <x> <y>` 执行 tap
- tap 后前端立即拉取一次新截图

### F6: 设备信息
- 获取设备屏幕分辨率 (`adb shell wm size`)，用于主 display 的坐标映射
- `wm size` 只反映主 display 分辨率，副 display 的分辨率可能不同
- 副 display 的实际尺寸应从截图 PNG 本身推断（读取图片宽高），不依赖 `wm size`
- 分辨率信息可在选择 display 后获取并缓存，但切换 display 时必须重新获取

## 非功能需求

- 只在 macOS 本地运行
- 优先简单、稳定、易调试
- 第一版用 HTTP 轮询截图，不用 WebSocket，不用视频流
- 所有通信走标准 HTTP：截图是 GET，点击是 POST
- 后端日志要能看到每一步操作（截图耗时、tap 坐标等）
- 前端用浏览器 DevTools Network 面板就能调试所有请求

## 多 Display 支持

很多 Android 设备有多个 display（物理屏 + 虚拟屏，常见于三星等设备）。

### Phase 1 的多 display 策略

| 能力 | 主 display | 副 display |
|------|-----------|-----------|
| 列出 | 必须 | 必须 |
| 用户可选 | 必须 | 必须 |
| 截图预览 | 必须（硬性验收） | 必须（硬性验收） |
| 点击控制 | 必须（硬性验收） | 尽力支持，视设备能力而定 |
| 坐标映射精确 | 必须 | 不作为硬性要求 |

### 具体说明

- 系统必须能列出所有可用 display（通过 SurfaceFlinger）
- 用户可以在 UI 下拉菜单中选择任意 display
- **主 display** 的判定规则：默认选第一个 active display；如果拿不到 active 信息，退回到列表中第一个
- **主 display** 必须完整支持预览和点击
- **副 display** 必须支持截图预览
- 副 display 的 `input tap` 可能不生效（取决于设备和 Android 版本对 `input -d <display_id>` 的支持），Phase 1 不作为硬性验收标准
- 如果副 display 的 tap 不生效，UI 上给出提示即可，不需要 fallback
- 后续阶段再补强副 display 的精确坐标映射和交互控制

### 坐标映射风险

- `wm size` 返回的分辨率是主 display 的，副 display 的分辨率可能不同
- `screencap -d <display_id>` 输出的图片尺寸就是该 display 的实际分辨率，可以从 PNG 头中读取
- Phase 1 对主 display 使用 `wm size` 做坐标映射；对副 display，可尝试从 PNG 图片尺寸推断
- 如果副 display 坐标映射不准，接受并记录，留待后续修正

## 技术约束

| 约束 | 原因 |
|------|------|
| 必须用 `adb`，不能 root | 通用性，不改手机 |
| 截图方案用 `screencap` | 已验证可用，最简单 |
| 后端 Python 3.11+ / FastAPI | 用户熟悉，生态好 |
| 前端 React 18 / Vite / TypeScript | 后续扩展方便 |
| Node 18+ | Vite 正常运行的下限 |
| Python 包管理优先 uv，否则 pip + venv | uv 更快更干净 |
| 后端端口 8000，前端端口 5173 | 默认不冲突 |
| 轮询间隔 500ms | 稳定，不给 adb 过大压力 |
| Phase 1 通信全走 HTTP | 简单、易调试、无状态 |
| 不用 scrcpy/minicap | Phase 1 保持简单，后续可选 |

## 技术风险

| 风险 | 影响 | 缓解 |
|------|------|------|
| `screencap` 输出混入 warning 文本 | PNG 损坏，前端显示不出来 | 截图校验：检查 PNG magic bytes，跳过非 PNG 前缀 |
| `screencap` 太慢（>500ms/帧） | 体验差但可接受 | Phase 1 不追求帧率，后续可换 minicap/scrcpy |
| `dumpsys SurfaceFlinger` 输出格式因设备而异 | 解析失败 | 先用宽松正则，遇到新格式再适配 |
| 副 display 的 `input tap` 不支持 | 副屏无法点击 | Phase 1 标记为尽力支持，不阻塞验收 |
| `wm size` 和 `screencap` 分辨率不一致 | 坐标映射偏差 | 从 PNG 图片本身读取实际尺寸作为映射基准 |
| adb wireless 连接不稳定 | 断连 | Phase 1 优先 USB |

## 验收标准（Phase 1 硬性）

1. `adb devices` 显示已授权设备
2. 启动后端后，`GET /api/devices` 返回设备列表
3. `GET /api/devices/{id}/displays` 返回所有 display
4. 选择主 display 后，`GET /api/devices/{id}/screenshot?display_id=xxx` 返回有效 PNG
5. Web UI 显示手机主画面，轮询持续刷新
6. 在 Web UI 上点击 Duolingo 的某个按钮，手机上对应按钮被触发
7. 坐标映射准确：点击 Web UI 上的元素位置 ≈ 手机上的对应位置
8. 如果截图数据被 warning 污染，后端能检测并清理，不返回损坏的图片
9. 整个流程无需手动改代码，一条命令启动

## 验收标准（Phase 1 软性 / 尽力）

- 副 display 可以预览
- 副 display 的 tap 在支持的设备上生效
- 副 display 坐标映射基本可用

## 后续阶段规划

### Phase 1.5: 通信优化（可选）
- 将 HTTP 轮询升级为 WebSocket 推送
- 后端主动推帧，减少延迟
- 支持动态调整帧率

### Phase 2: OCR + 题目识别
- 对截图做 OCR，提取题目文本和选项
- 识别当前页面类型（选择题 / 填空题 / 翻译题）

### Phase 3: LLM 答题
- 将识别结果送入本地 LLM
- 生成答案建议
- 可选：自动点击提交

### Phase 4: 全流程自动化
- 自动检测题目 → 识别 → 答题 → 提交 → 等待下一题
- 多 display 精确坐标映射
- 错误处理和重试
