# AGENT.md — AI 开发助手指南

本文件面向 AI 编程助手（以及新加入的开发者），帮助快速理解项目结构、约定与常见任务。

## 项目概述

**班级工具箱（ClassToolbox）**：面向班主任/班委的离线 Windows 桌面工具集合。
单文件 exe、双击即用、无网络依赖、无账号系统。

- 语言：Python 3.10+（当前在 3.14 上开发验证）
- GUI：PySide6（≥6.5）
- 存储：SQLite（标准库 sqlite3，WAL 模式）
- 打包：PyInstaller（onefile + windowed）

## 常用命令

```bash
# 安装依赖
python -m pip install -r requirements.txt

# 开发运行
python main.py

# 运行服务层测试（31 个用例，无 GUI 依赖）
python -m unittest discover -s tests -v

# 离屏 GUI 冒烟测试（8 页面全部加载）
python tests/smoke_gui.py

# 静态检查
python -m pyflakes app/ main.py tests/

# 生成应用图标 app.ico（打包前执行）
python make_icon.py

# 打包单文件 exe（输出 dist/班级工具箱.exe）
python -m PyInstaller --noconfirm --clean --onefile --windowed --icon "app.ico" --name "班级工具箱" main.py
# 或直接运行 build.bat
```

## 目录结构

```text
main.py                  程序入口：日志 → 实例检测 → 数据库 → 全局异常钩子 → 主窗口
app/
  config.py              全局常量（版本、默认值、类型字典）
  paths.py               路径管理（%APPDATA%\ClassToolbox，兼容 PyInstaller onefile/sys._MEIPASS）
  logger.py              日志（控制台 + 滚动文件 logs/app.log）
  database.py            SQLite 封装（WAL、建表、统一中文异常、wipe_all_data）
  single_instance.py     实例检测（多开允许，仅日志提示）
  utils.py               AppError、日期、CSV、哈希等纯工具（不依赖 Qt）
  models/                dataclass：Student/Course/DutyAssignment/Event/Todo
  services/              全部业务逻辑（界面层不直接写 SQL）
    student_service.py     名单增删改查/搜索（LIKE 通配符已转义）/CSV
    course_service.py      课程单元格 upsert（UNIQUE(day,period)）
    duty_service.py        值日查询/按周自动轮换生成/导出
    event_service.py       倒计时事件（置顶优先排序）
    todo_service.py        待办/完成统计/今日到期
    roll_call_service.py   点名不重复池 + 历史
    settings_service.py    设置键值（班级名称/节数/密码/滚动速度）
    backup_service.py      备份（backup API）/恢复（校验+临时文件原子替换）
  ui/
    main_window.py       主窗口（导航+页面堆栈+自动刷新+回屏保护）
    sidebar.py           左侧导航
    icon.py              代码生成应用图标（多分辨率）
    style.py             全局 QSS 样式表
    pages/               8 个功能页（base_page.py 提供签名刷新基类）
    widgets/             Toast 轻提示、确认弹窗、dialog_helper（模态置顶）
make_icon.py             打包前生成 app.ico（PySide6 离屏渲染）
tests/
  test_services.py       服务层自动化测试（31 个用例）
  smoke_gui.py           离屏 GUI 冒烟
  test_smoke.md          验收清单与历史结果
build.bat                一键打包脚本
```

## 核心约定（修改代码前必读）

### 1. 异常处理
- 所有面向用户的错误用 `AppError`（`app/utils.py`），消息为简体中文。
- 数据库异常在 `Database` 层统一捕获 → 写日志 → 转 AppError；UI 层用 `show_error()` 展示。
- `main.py` 有全局 `sys.excepthook`，未捕获异常写日志并弹窗，不允许无声崩溃。

### 2. 数据访问
- SQL 只写在 `app/services/`（及 `database.py`），界面层只调服务。
- 参数化查询；用户输入进 LIKE 前必须转义 `% _ \`（见 student_service.list_all）。
- 连接为 WAL 模式：`query()` 后 commit 以看到其他实例的写入（多开同步）。

### 3. 页面刷新（性能关键）
- 表格类页面继承 `SmartRefreshPage`（`pages/base_page.py`）：
  - 实现 `_collect_data()`（返回可 JSON 序列化的数据快照）与 `_do_refresh()`（重建表格）。
  - `refresh()` 自动对比数据签名，**内容没变则零重建**（防卡顿/闪烁的关键机制）。
- 本地写入数据后调用 `invalidate_refresh()` 强制下次重建。
- 重大数据变更（如清空全部）后调用主窗口 `_invalidate_all_pages()`。
- 名单页 `_do_refresh` 用 `setUpdatesEnabled(False)` 批量填充，并恢复选中行/滚动位置。

### 4. 危险操作
- 删除类操作：`confirm_delete()` 二次确认 → `require_admin()` 密码验证 → 执行。
- 清空全部数据：三重确认（危险弹窗 → 输入「清空」→ 管理员密码）+ 自动备份。

### 5. UI 约定
- 全部界面文字为简体中文。
- 弹窗一律调用 `dialog_helper.setup_dialog()`（应用级模态 + 置顶，防止被主窗挡住）。
- 不引用外部图片/字体/网络资源；图标由 `icon.py` 用 QPainter 代码生成。
- 主窗口位置由 `_ensure_on_screen()` 保证在可见屏幕内（小屏自适应 90%）。

### 6. 路径
- 一切数据路径经 `paths.py`；禁止假设 exe 所在目录可写。
- 数据：`%APPDATA%\ClassToolbox\data.db`；日志：同目录 `logs/app.log`。

## 修改后自检清单

1. `python -m unittest discover -s tests -v` 全过（31 个）
2. `python tests/smoke_gui.py` 通过（8 页面加载）
3. `python -m pyflakes app/ main.py tests/` 零告警
4. 新功能补对应单元测试（写进 tests/test_services.py）
5. 更新 README.md 版本日志（app/config.py 的 APP_VERSION 同步递增）

## 已知历史问题（勿重蹈覆辙）

- PySide6 6.12 移除了 `QDate.toPyDate()` → 统一走「字符串 + parse_date」转换。
- Qt 滑块不支持反向 setRange → 用 `setInvertedAppearance(True)`。
- `QPropertyAnimation` 不能直接动画 Python property → 用 QTimer 帧驱动（见点名弹跳特效）。
- QDate/QPropertyAnimation 等漏导入 → pyflakes 可捕获，提交前必跑。
- 窗口可能被 Qt 恢复到屏幕外 → `_ensure_on_screen()` 双保险，删除此方法前需充分测试。
