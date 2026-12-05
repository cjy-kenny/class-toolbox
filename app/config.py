"""全局常量配置。"""

APP_NAME = "班级工具箱"
APP_VERSION = "1.3.2"
ORG_NAME = "ClassToolbox"

# 数据文件
DB_FILE_NAME = "data.db"
LOG_FILE_NAME = "app.log"

# 默认设置
DEFAULT_CLASS_NAME = "我的班级"
DEFAULT_PERIOD_COUNT = 8   # 课程表每天默认节次
MIN_PERIOD_COUNT = 4
MAX_PERIOD_COUNT = 12

# 值日类型（顺序即自动轮换的顺序）
DUTY_TYPES = ["卫生", "纪律", "黑板", "其他"]

# 倒计时事件类型
EVENT_TYPES = ["考试", "活动", "班会", "其他"]

# 待办优先级：1 高 / 2 中 / 3 低
PRIORITIES = {1: "高", 2: "中", 3: "低"}

# 星期名称：索引 0 = 周一，与 date.weekday() 对齐
WEEKDAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# 随机点名
ROLL_CALL_HISTORY_LIMIT = 20   # 点名页显示最近记录条数
ROLL_CALL_ANIMATION_MS = 1000  # （保留：旧版固定动画时长，现由速度设置替代）
ROLL_CALL_MIN_INTERVAL_MS = 20    # 滚动最快间隔（毫秒）
ROLL_CALL_MAX_INTERVAL_MS = 200   # 滚动最慢间隔（毫秒）
ROLL_CALL_DEFAULT_INTERVAL_MS = 60  # 默认滚动间隔（毫秒）
