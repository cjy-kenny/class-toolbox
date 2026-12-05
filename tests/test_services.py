"""服务层自动化测试（不依赖图形界面，覆盖数据库、全部服务与备份恢复）。

运行方式：在项目根目录执行
    python -m unittest discover -s tests -v
"""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Database  # noqa: E402
from app.models import DutyAssignment, Event, Student, Todo  # noqa: E402
from app.services.backup_service import BackupService  # noqa: E402
from app.services.course_service import CourseService  # noqa: E402
from app.services.duty_service import DutyService  # noqa: E402
from app.services.event_service import EventService  # noqa: E402
from app.services.roll_call_service import RollCallService  # noqa: E402
from app.services.settings_service import SettingsService  # noqa: E402
from app.services.student_service import StudentService  # noqa: E402
from app.services.todo_service import TodoService  # noqa: E402
from app.utils import AppError, remaining_days, week_dates_of  # noqa: E402


class ServiceTestCase(unittest.TestCase):
    """每个用例使用独立的临时数据库。"""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="classtoolbox_test_")
        self.db = Database(os.path.join(self.tmp_dir, "data.db"))
        self.db.connect()

    def tearDown(self):
        self.db.close()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)


class TestSettings(ServiceTestCase):
    def test_default_settings(self):
        """首次启动自动写入默认设置。"""
        s = SettingsService(self.db)
        self.assertEqual(s.class_name(), "我的班级")
        self.assertEqual(s.period_count(), 8)
        self.assertFalse(s.admin_enabled())

    def test_class_name_validation(self):
        s = SettingsService(self.db)
        with self.assertRaises(AppError):
            s.set_class_name("   ")
        s.set_class_name("三(2)班")
        self.assertEqual(s.class_name(), "三(2)班")

    def test_admin_password(self):
        s = SettingsService(self.db)
        s.set_admin_password("1234")
        self.assertTrue(s.verify_admin_password("1234"))
        self.assertFalse(s.verify_admin_password("abcd"))
        s.set_admin_enabled(True)
        self.assertTrue(s.admin_enabled())


class TestStudents(ServiceTestCase):
    def setUp(self):
        super().setUp()
        self.service = StudentService(self.db)

    def test_add_and_list(self):
        self.service.add(Student(name="张三", student_no="01"))
        self.service.add(Student(name="李四"))
        students = self.service.list_all()
        self.assertEqual([s.name for s in students], ["张三", "李四"])
        self.assertTrue(students[0].active)

    def test_name_required(self):
        with self.assertRaises(AppError):
            self.service.add(Student(name="  "))

    def test_update_and_search(self):
        sid = self.service.add(Student(name="王五", student_no="03"))
        s = self.service.get(sid)
        s.name = "王五五"
        s.active = False
        self.service.update(s)
        again = self.service.get(sid)
        self.assertEqual(again.name, "王五五")
        self.assertFalse(again.active)
        self.assertEqual(len(self.service.list_all(keyword="王五")), 1)
        self.assertEqual(len(self.service.list_all(keyword="不存在")), 0)

    def test_import_rows_skips_header_and_blank(self):
        rows = [
            ["姓名", "学号", "性别", "小组", "备注"],
            ["赵六", "06", "男", "一组", ""],
            ["", "", "", "", ""],
            ["钱七", "07", "女", "二组", "转学生"],
        ]
        ok, errors = self.service.import_rows(rows)
        self.assertEqual(ok, 2)
        self.assertEqual(errors, [])
        self.assertEqual(len(self.service.list_all()), 2)

    def test_search_escapes_wildcards(self):
        """搜索词中的 % / _ 按字面匹配，不做 LIKE 通配符。"""
        self.service.add(Student(name="张三"))
        self.service.add(Student(name="百分百%先生"))
        self.service.add(Student(name="下划线_名字"))
        self.assertEqual(len(self.service.list_all(keyword="%")), 1)
        self.assertEqual(self.service.list_all(keyword="%")[0].name, "百分百%先生")
        self.assertEqual(len(self.service.list_all(keyword="_")), 1)
        self.assertEqual(len(self.service.list_all(keyword="张三")), 1)
        self.assertEqual(len(self.service.list_all(keyword="100%")), 0)

    def test_delete_cascades(self):
        """删除学生时其值日安排一并级联删除。"""
        sid = self.service.add(Student(name="孙八"))
        duty = DutyService(self.db)
        duty.add(DutyAssignment(duty_date="2026-01-10", student_id=sid, duty_type="卫生"))
        self.service.delete(sid)
        row = self.db.query_one(
            "SELECT COUNT(*) AS c FROM duty_assignments WHERE student_id = ?", (sid,))
        self.assertEqual(row["c"], 0)
        self.assertIsNone(self.service.get(sid))


class TestCourse(ServiceTestCase):
    def test_upsert_and_clear(self):
        service = CourseService(self.db)
        service.set_cell(1, 1, "数学", "张老师", "301")
        self.assertEqual(service.get_cell(1, 1).subject, "数学")
        service.set_cell(1, 1, "语文", "", "")
        self.assertEqual(service.get_cell(1, 1).subject, "语文")
        service.set_cell(1, 1, "", "", "")
        self.assertIsNone(service.get_cell(1, 1))

    def test_list_week(self):
        service = CourseService(self.db)
        service.set_cell(3, 2, "英语", "", "")
        week = service.list_week()
        self.assertIn((3, 2), week)

    def test_invalid_params(self):
        service = CourseService(self.db)
        with self.assertRaises(AppError):
            service.set_cell(8, 1, "数学", "", "")
        with self.assertRaises(AppError):
            service.set_cell(1, 0, "数学", "", "")


class TestDuty(ServiceTestCase):
    def test_generate_week(self):
        students = StudentService(self.db)
        for name in ("甲", "乙", "丙", "丁", "戊"):
            students.add(Student(name=name))
        duty = DutyService(self.db)
        monday = week_dates_of(date.today())[0]
        count = duty.generate_week(monday, 3)
        self.assertEqual(count, 21)  # 7 天 × 每天 3 人
        rows = duty.list_range(monday.isoformat(),
                               (monday + timedelta(days=6)).isoformat())
        self.assertEqual(len(rows), 21)
        for a in rows:
            self.assertIn(a.duty_type, ["卫生", "纪律", "黑板", "其他"])

    def test_generate_requires_students(self):
        duty = DutyService(self.db)
        with self.assertRaises(AppError):
            duty.generate_week(date.today(), 3)

    def test_regenerate_replaces(self):
        students = StudentService(self.db)
        students.add(Student(name="甲"))
        duty = DutyService(self.db)
        monday = week_dates_of(date.today())[0]
        duty.generate_week(monday, 2)
        duty.generate_week(monday, 1)  # 重新生成覆盖旧安排
        rows = duty.list_range(monday.isoformat(),
                               (monday + timedelta(days=6)).isoformat())
        self.assertEqual(len(rows), 7)

    def test_export_rows(self):
        students = StudentService(self.db)
        students.add(Student(name="甲"))
        duty = DutyService(self.db)
        monday = week_dates_of(date.today())[0]
        duty.generate_week(monday, 1)
        rows = duty.export_rows(monday.isoformat(),
                                (monday + timedelta(days=6)).isoformat())
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0][2], "甲")


class TestRollCall(ServiceTestCase):
    def test_no_repeat_pool(self):
        """本轮不重复：3 名学生每名恰被点到一次。"""
        students = StudentService(self.db)
        for i in range(3):
            students.add(Student(name=f"学生{i}"))
        svc = RollCallService(self.db)
        drawn = []
        while True:
            s = svc.draw(no_repeat=True)
            if s is None:
                break
            drawn.append(s.id)
            svc.record(s.id)
        self.assertEqual(len(drawn), 3)
        self.assertEqual(len(set(drawn)), 3)
        self.assertEqual(len(svc.recent()), 3)

    def test_draw_without_students(self):
        svc = RollCallService(self.db)
        self.assertIsNone(svc.draw(no_repeat=False))

    def test_disabled_students_excluded(self):
        students = StudentService(self.db)
        sid1 = students.add(Student(name="启用"))
        sid2 = students.add(Student(name="停用"))
        s2 = students.get(sid2)
        s2.active = False
        students.update(s2)
        svc = RollCallService(self.db)
        for _ in range(20):
            s = svc.draw(no_repeat=False)
            self.assertEqual(s.id, sid1)

    def test_reset_pool(self):
        students = StudentService(self.db)
        for i in range(2):
            students.add(Student(name=f"学生{i}"))
        svc = RollCallService(self.db)
        svc.draw(no_repeat=True)
        self.assertEqual(svc.remaining_count(), 1)
        svc.reset_pool()
        self.assertEqual(svc.remaining_count(), 2)


class TestEvents(ServiceTestCase):
    def test_upcoming_sorted_pinned_first(self):
        svc = EventService(self.db)
        today = date.today()
        svc.add(Event(title="普通", event_date=(today + timedelta(days=5)).isoformat()))
        svc.add(Event(title="置顶远", event_date=(today + timedelta(days=10)).isoformat(),
                      pinned=True))
        upcoming = svc.upcoming(3)
        self.assertEqual(upcoming[0].title, "置顶远")
        self.assertEqual(upcoming[1].title, "普通")

    def test_title_required(self):
        svc = EventService(self.db)
        with self.assertRaises(AppError):
            svc.add(Event(title="", event_date="2026-01-01"))

    def test_invalid_date(self):
        svc = EventService(self.db)
        with self.assertRaises(AppError):
            svc.add(Event(title="考试", event_date="2026/01/01"))

    def test_toggle_pin_and_delete(self):
        svc = EventService(self.db)
        eid = svc.add(Event(title="班会", event_date="2026-05-01"))
        svc.set_pinned(eid, True)
        self.assertTrue(svc.get(eid).pinned)
        svc.delete(eid)
        self.assertIsNone(svc.get(eid))


class TestTodos(ServiceTestCase):
    def test_count_and_complete(self):
        svc = TodoService(self.db)
        svc.add(Todo(title="收作业", due_date=date.today().isoformat()))
        svc.add(Todo(title="备课"))
        self.assertEqual(svc.count_uncompleted(), 2)
        self.assertEqual(len(svc.due_today()), 1)
        tid = svc.list_all()[0].id
        svc.set_completed(tid, True)
        self.assertEqual(svc.count_uncompleted(), 1)
        unfinished = svc.list_all("unfinished")
        self.assertTrue(unfinished and all(not t.completed for t in unfinished))
        finished = svc.list_all("finished")
        self.assertTrue(all(t.completed for t in finished))

    def test_title_required(self):
        svc = TodoService(self.db)
        with self.assertRaises(AppError):
            svc.add(Todo(title=" "))


class TestWipeAll(ServiceTestCase):
    def test_wipe_all(self):
        """清空全部业务数据：业务表为 0、settings 保留、自增重置。"""
        from app.models import Event, Todo
        from app.services.course_service import CourseService
        from app.services.duty_service import DutyService
        from app.services.event_service import EventService
        from app.services.roll_call_service import RollCallService
        from app.services.todo_service import TodoService
        from datetime import date
        svc = StudentService(self.db)
        sid = svc.add(Student(name="张三", student_no="01"))
        CourseService(self.db).set_cell(1, 1, "数学", "", "")
        DutyService(self.db).generate_week(date.today(), 1)
        EventService(self.db).add(Event(title="考试", event_date="2026-06-01"))
        TodoService(self.db).add(Todo(title="收作业"))
        RollCallService(self.db).record(sid)
        self.db.set_setting("class_name", "三(2)班")

        total = self.db.wipe_all_data()
        self.assertGreater(total, 0)
        for table in ("students", "courses", "duty_assignments", "events",
                      "todos", "roll_call_history"):
            row = self.db.query_one(f"SELECT COUNT(*) AS c FROM {table}")
            self.assertEqual(row["c"], 0, table)
        # 设置保留
        self.assertEqual(self.db.get_setting("class_name"), "三(2)班")
        # 自增重置：新学生 id 从 1 开始
        new_id = svc.add(Student(name="李四"))
        self.assertEqual(new_id, 1)


class TestUtils(unittest.TestCase):
    def test_week_dates(self):
        """2026-01-01 是周四，所在周应为 2025-12-29（周一）~ 2026-01-04（周日）。"""
        dates = week_dates_of(date(2026, 1, 1))
        self.assertEqual(dates[0].isoformat(), "2025-12-29")
        self.assertEqual(dates[0].weekday(), 0)
        self.assertEqual(dates[-1].weekday(), 6)

    def test_remaining_days(self):
        self.assertEqual(remaining_days(date.today().isoformat()), 0)
        self.assertEqual(remaining_days((date.today() + timedelta(days=3)).isoformat()), 3)


class TestBackup(ServiceTestCase):
    def test_backup_and_restore(self):
        students = StudentService(self.db)
        students.add(Student(name="备份前学生"))
        backup_path = os.path.join(self.tmp_dir, "backup.db")
        service = BackupService(self.db)
        service.backup(backup_path)
        students.add(Student(name="备份后学生"))
        self.assertEqual(len(students.list_all()), 2)
        # 恢复备份：数据应回到备份时状态
        service.restore(backup_path)
        self.db.connect()  # 恢复后连接关闭，重新连接验证
        self.assertEqual([s.name for s in StudentService(self.db).list_all()],
                         ["备份前学生"])

    def test_restore_rejects_invalid_file(self):
        bad = os.path.join(self.tmp_dir, "bad.db")
        with open(bad, "w", encoding="utf-8") as f:
            f.write("这不是一个数据库文件")
        with self.assertRaises(AppError):
            BackupService(self.db).restore(bad)


if __name__ == "__main__":
    unittest.main()
