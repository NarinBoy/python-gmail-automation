import os
import sys
import base64
import json
import shutil
import datetime
import tempfile
import threading
import mimetypes
import subprocess
import unicodedata
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, filedialog
from tkcalendar import Calendar
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# ให้หาไฟล์ config/เทมเพลต/token เจอเสมอ ไม่ว่าจะเปิดโปรแกรมจากโฟลเดอร์ไหน
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# If modifying these scopes, delete the file token.json.
SCOPES = ['https://www.googleapis.com/auth/gmail.send']

# Config Files
CLIENT_SECRET_FILE = 'client_secret.json'
CONFIG_FILE = 'config.json'
TEMPLATE_FILE_1DAY = 'email_template_1day.html'  # เทมเพลตสำหรับเดินทาง 1 วัน
TEMPLATE_FILE_2DAY = 'email_template_2day.html'  # เทมเพลตสำหรับเดินทาง 2 วัน
EMAIL_SUBJECT = "ขออนุมัติเดินทางไปปฏิบัติงานสำหรับนักศึกษาฝึกงาน"

THUMB_SIZE = 64  # ขนาดภาพตัวอย่างไฟล์แนบ (พิกเซล)
FILE_NAME_MAX_PX = 240  # ชื่อไฟล์ยาวกว่านี้จะถูกย่อด้วย "…" ให้อยู่บรรทัดเดียว (แถวไฟล์จะได้ไม่สูง)
# ชนิดไฟล์ที่ Quick Look ทำภาพตัวอย่างได้ (ชนิดอื่น qlmanage จะค้างรอจนหมดเวลา จึงไม่เรียกเลย)
PREVIEW_EXTS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".heic", ".bmp", ".tif", ".tiff", ".webp",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".pages", ".numbers", ".key",
    ".txt", ".rtf", ".csv", ".md", ".html", ".htm",
}

THAI_MONTHS = [
    "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
    "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"
]

selected_files = []    # ไฟล์แนบทั้งหมด (เรียงตามลำดับที่เพิ่ม)
sending = False        # กำลังส่งอีเมลอยู่หรือไม่ (กันปิดโปรแกรมกลางคัน)
_thumb_cache = {}      # path -> PhotoImage (None = ไม่มีภาพตัวอย่าง) เก็บอ้างอิงไว้ ไม่งั้น Tk จะลบรูปทิ้ง
_thumb_pending = set() # path ที่กำลังสร้างภาพตัวอย่างอยู่ (กันสร้างซ้ำ)
_thumb_labels = {}     # path -> Label ที่แสดงภาพตัวอย่างของไฟล์นั้น

def load_config():
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f"Error loading config: {e}")
    return {"to_email": "", "cc_emails": []}

def load_template(template_file, travel_dates_thai, travel_dates_numeric):
    try:
        if os.path.exists(template_file):
            with open(template_file, 'r', encoding='utf-8') as f:
                content = f.read()
                content = content.replace("{travel_dates_thai}", travel_dates_thai)
                return content.replace("{travel_dates_numeric}", travel_dates_numeric)
    except Exception as e:
        print(f"Error loading template: {e}")
    return f"ขออนุมัติเดินทางวันที่ {travel_dates_thai}"

def save_token(creds):
    with open('token.json', 'w') as token:
        token.write(creds.to_json())

def get_gmail_service():
    creds = None
    if os.path.exists('token.json'):
        try:
            creds = Credentials.from_authorized_user_file('token.json', SCOPES)
        except Exception:
            creds = None  # token.json อ่านไม่ได้ → ขอสิทธิ์ใหม่
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            save_token(creds)
        except Exception:
            creds = None  # refresh token หมดอายุ/ถูกเพิกถอน → ขอสิทธิ์ใหม่
    if not creds or not creds.valid:
        if not os.path.exists(CLIENT_SECRET_FILE):
            raise FileNotFoundError(f"ไม่พบไฟล์ {CLIENT_SECRET_FILE}")
        flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, SCOPES)
        creds = flow.run_local_server(port=0)
        save_token(creds)
    return build('gmail', 'v1', credentials=creds)

# --- Date helpers ---

def format_thai_date(d):
    # ปีพุทธศักราช = ค.ศ. + 543
    return f"{d.day} {THAI_MONTHS[d.month - 1]} {d.year + 543}"

def format_numeric_date(d):
    return f"{d.strftime('%d/%m')}/{d.year + 543}"

def build_travel_dates():
    # คืนค่า (วันที่แบบไทย, วันที่แบบตัวเลข, ไฟล์เทมเพลต) ตามโหมด 1/2 วัน
    d1 = cal1.get_date()
    if day_count_var.get() == 2:
        d2 = cal2.get_date()
        return (
            f"{format_thai_date(d1)} และ {format_thai_date(d2)}",
            f"{format_numeric_date(d1)} และ {format_numeric_date(d2)}",
            TEMPLATE_FILE_2DAY,
        )
    return format_thai_date(d1), format_numeric_date(d1), TEMPLATE_FILE_1DAY

# --- File helpers ---

def file_meta(path):
    ext = os.path.splitext(path)[1].lstrip(".").upper() or "ไฟล์"
    try:
        return f"{ext} · {format_size(os.path.getsize(path))}"
    except OSError:
        return ext

def ellipsize(text, font, max_px):
    # ย่อชื่อไฟล์ให้พอดีบรรทัดเดียว เก็บนามสกุลไฟล์ไว้ เช่น "แบบฟอร์มขออนุมัติเดิ….pdf"
    # และไม่ตัดสระบน/ล่างหรือวรรณยุกต์ไทยแยกออกจากพยัญชนะ
    f = tkfont.Font(font=font)
    if f.measure(text) <= max_px:
        return text
    stem, ext = os.path.splitext(text)
    keep = len(stem)
    while keep > 1:
        keep -= 1
        while keep > 0 and unicodedata.category(stem[keep]) == "Mn":
            keep -= 1
        candidate = stem[:keep] + "…" + ext
        if f.measure(candidate) <= max_px:
            return candidate
    return "…" + ext

def format_size(n):
    for unit in ("B", "KB", "MB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"

def make_thumbnail(path, size):
    # สร้างภาพตัวอย่าง คืน (ไฟล์ png, โฟลเดอร์ชั่วคราวที่ต้องลบทีหลัง) หรือ (None, None)
    # macOS ใช้ Quick Look (qlmanage) ทำภาพตัวอย่างได้ทั้ง PDF, Word, Excel, รูปภาพ
    ext = os.path.splitext(path)[1].lower()
    if sys.platform == "darwin" and ext in PREVIEW_EXTS and shutil.which("qlmanage"):
        tmp = tempfile.mkdtemp(prefix="gmail_thumb_")
        try:
            subprocess.run(["qlmanage", "-t", "-s", str(size), "-o", tmp, path],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8)
        except Exception:
            pass
        out = os.path.join(tmp, os.path.basename(path) + ".png")
        if os.path.exists(out):
            return out, tmp
        shutil.rmtree(tmp, ignore_errors=True)
    # ระบบอื่น: Tk เปิดได้เองเฉพาะ PNG/GIF
    if path.lower().endswith((".png", ".gif")):
        return path, None
    return None, None

def open_file(path):
    # เปิดไฟล์ด้วยโปรแกรมปกติของเครื่อง เพื่อดูไฟล์เต็มก่อนส่ง
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", path])
        elif os.name == "nt":
            os.startfile(path)
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception as e:
        set_status("error", f"เปิดไฟล์ไม่ได้: {e}")

# --- Widgets ---

class FlatButton(tk.Label):
    # ปุ่มแบบแบนที่ทำจาก Label เพราะ tk.Button บน macOS ไม่ยอมใช้สีพื้นหลังที่กำหนด (จะเป็นปุ่มเทาเสมอ)
    def __init__(self, master, text, command, font, bg, fg, hover_bg,
                 border=None, disabled_bg=None, padx=14, pady=8, **kw):
        super().__init__(master, text=text, font=font, padx=padx, pady=pady, cursor="hand2",
                         highlightthickness=1 if border else 0,
                         highlightbackground=border or bg, highlightcolor=border or bg, **kw)
        self._command = command
        self._enabled = True
        self._hover = False
        self.set_colors(bg, fg, hover_bg, disabled_bg)
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._on_click)

    def set_colors(self, bg, fg, hover_bg, disabled_bg=None):
        self._bg, self._fg, self._hover_bg = bg, fg, hover_bg
        self._disabled_bg = disabled_bg or bg
        self._paint()

    def set_enabled(self, enabled):
        self._enabled = enabled
        self.config(cursor="hand2" if enabled else "arrow")
        self._paint()

    def _paint(self):
        if not self._enabled:
            bg = self._disabled_bg
        elif self._hover:
            bg = self._hover_bg
        else:
            bg = self._bg
        self.config(bg=bg, fg=self._fg)

    def _set_hover(self, value):
        self._hover = value
        self._paint()

    def _on_click(self, event):
        # ทำงานเมื่อปล่อยเมาส์ภายในปุ่มเท่านั้น (กดแล้วลากออกไปปล่อยข้างนอก = ยกเลิก)
        if self._enabled and 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self._command()

class DatePicker(tk.Label):
    # ช่องเลือกวันที่: คลิกตรงไหนของช่องก็เปิดปฏิทิน เลือกวันแล้วปิดเอง
    # ใช้แทน tkcalendar.DateEntry ที่บน macOS ต้องกดลูกศรเล็กๆ และปฏิทินปิดเองเพราะปัญหา focus
    def __init__(self, master, font, date=None, on_change=None):
        super().__init__(master, font=font, width=20, anchor="w", padx=10, pady=5,
                         bg=BG_WHITE, fg=TEXT_MAIN, cursor="hand2",
                         highlightbackground=BORDER_GRAY, highlightcolor=BORDER_GRAY, highlightthickness=1)
        self._date = date or datetime.date.today()
        self._font = font
        self._on_change = on_change
        self._popup = None
        self._refresh()
        self.bind("<Button-1>", self.open_calendar)
        self.bind("<Enter>", lambda e: self.config(highlightbackground=ACCENT))
        self.bind("<Leave>", lambda e: self.config(highlightbackground=BORDER_GRAY))

    def get_date(self):
        return self._date

    def set_date(self, d):
        self._date = d
        self._refresh()

    def _refresh(self):
        self.config(text=f"📅  {format_thai_date(self._date)}")

    def open_calendar(self, event=None):
        if self._popup is not None and self._popup.winfo_exists():
            self._popup.lift()
            return
        top = tk.Toplevel(self)
        top.title("เลือกวันที่")
        top.resizable(False, False)
        top.transient(self.winfo_toplevel())
        options = dict(selectmode="day", year=self._date.year, month=self._date.month,
                       day=self._date.day, font=self._font, background=ACCENT,
                       foreground="white", borderwidth=0, firstweekday="sunday")
        try:
            cal = Calendar(top, locale="th_TH", **options)  # ชื่อเดือน/วันเป็นภาษาไทย
        except Exception:
            cal = Calendar(top, **options)
        cal.pack(padx=8, pady=8)
        cal.bind("<<CalendarSelected>>", lambda e: self._pick(cal.selection_get()))
        top.bind("<Escape>", lambda e: self._close())
        top.protocol("WM_DELETE_WINDOW", self._close)
        top.geometry(f"+{self.winfo_rootx()}+{self.winfo_rooty() + self.winfo_height() + 4}")
        self._popup = top
        top.grab_set()  # ล็อกให้เลือกวันที่ให้เสร็จก่อน (ปิดได้ด้วย Esc หรือปุ่มปิดหน้าต่าง)
        top.focus_force()

    def _pick(self, d):
        if d:
            self._date = d
            self._refresh()
        self._close()
        if self._on_change:
            self._on_change()

    def _close(self):
        if self._popup is not None:
            self._popup.grab_release()
            self._popup.destroy()
            self._popup = None

# --- GUI callbacks ---

def set_day_mode(n):
    day_count_var.set(n)
    update_day_mode()

def _ensure_second_day_after_first():
    # โหมด 2 วัน: ถ้าวันที่สองไม่อยู่หลังวันแรก ให้เลื่อนเป็นวันถัดจากวันแรกอัตโนมัติ
    if day_count_var.get() == 2 and cal2.get_date() <= cal1.get_date():
        cal2.set_date(cal1.get_date() + datetime.timedelta(days=1))

def on_first_date_changed():
    _ensure_second_day_after_first()
    refresh_summary()

def update_day_mode():
    # จัดสีปุ่ม segmented และแสดง/ซ่อนช่องวันที่สองตามโหมด
    one_day = day_count_var.get() == 1
    for btn, selected in ((btn_seg1, one_day), (btn_seg2, not one_day)):
        if selected:
            btn.set_colors(ACCENT, "white", ACCENT)
        else:
            btn.set_colors(BG_WHITE, TEXT_SUB, SEG_HOVER)
    if one_day:
        lbl_from.config(text="วันที่")
        lbl_to.grid_remove()
        cal2.grid_remove()
    else:
        lbl_from.config(text="วันแรก")
        lbl_to.grid()
        cal2.grid()
        _ensure_second_day_after_first()
    refresh_summary()

def refresh_summary(event=None):
    try:
        travel_dates_thai, _, _ = build_travel_dates()
        summary_dates.config(text=travel_dates_thai)
    except Exception:
        summary_dates.config(text="—")
    if selected_files:
        # แสดงแค่จำนวนและขนาดรวม (ชื่อไฟล์ดูได้ในการ์ดไฟล์แนบและในกล่องยืนยันก่อนส่ง) การ์ดจะได้ไม่สูงขึ้นตามจำนวนไฟล์
        total = sum(os.path.getsize(p) for p in selected_files if os.path.exists(p))
        summary_file.config(text=f"{len(selected_files)} ไฟล์ · รวม {format_size(total)}", fg=TEXT_MAIN)
    else:
        summary_file.config(text="ไม่มีไฟล์แนบ", fg=TEXT_SUB)
    _fit_file_list()

def set_status(kind, text):
    colors = {"idle": TEXT_SUB, "sending": ACCENT, "success": GREEN, "error": RED}
    status_label.config(text=text, fg=colors.get(kind, TEXT_SUB))
    _fit_file_list()  # ข้อความ error ยาวหลายบรรทัดทำให้หน้าต่างสูงขึ้น

def select_files():
    # เลือกได้หลายไฟล์พร้อมกัน (กด Cmd/Ctrl ค้างแล้วคลิก) หรือกดเพิ่มทีละไฟล์ก็ได้
    paths = filedialog.askopenfilenames(title="เลือกไฟล์แนบ (เลือกได้หลายไฟล์)")
    if paths:
        add_files(paths)

def add_files(paths):
    for p in paths:
        if p not in selected_files:  # ไม่แนบไฟล์เดียวกันซ้ำ
            selected_files.append(p)
    render_files()
    refresh_summary()
    file_canvas.yview_moveto(1.0)  # ถ้ารายการเลื่อนได้ ให้เห็นไฟล์ที่เพิ่งเพิ่ม (อยู่ล่างสุด)

def remove_file(path):
    if path in selected_files:
        selected_files.remove(path)
    _thumb_cache.pop(path, None)
    render_files()
    refresh_summary()

def render_files():
    # วาดรายการไฟล์ใหม่ทั้งหมด (ภาพตัวอย่างที่โหลดแล้วอยู่ใน cache ไม่ต้องสร้างใหม่)
    for w in file_list.winfo_children():
        w.destroy()
    _thumb_labels.clear()
    file_empty.pack_forget()
    file_area.pack_forget()
    file_add_row.pack_forget()
    if not selected_files:
        file_empty.pack(fill="x")
    else:
        file_area.pack(fill="x")
        file_add_row.pack(fill="x", pady=(10, 0))
        for i, path in enumerate(selected_files):
            _make_file_row(path, first=(i == 0))
    _fit_file_list()

def _make_file_row(path, first):
    # แถวกะทัดรัด: [ภาพตัวอย่าง] ชื่อไฟล์ / ชนิด·ขนาด ............ [ลบ]
    row = tk.Frame(file_list, bg=BG_WHITE)
    row.pack(fill="x", pady=(0 if first else 8, 0))
    box = tk.Frame(row, bg=BTN_GRAY, width=THUMB_SIZE + 8, height=THUMB_SIZE + 8,
                   highlightbackground=BORDER_GRAY, highlightthickness=1, cursor="hand2")
    box.pack_propagate(False)
    box.pack(side="left")
    thumb = tk.Label(box, bg=BTN_GRAY, fg=TEXT_SUB, font=tiny_font, cursor="hand2")
    thumb.pack(expand=True)
    for w in (box, thumb):
        w.bind("<Button-1>", lambda e, p=path: open_file(p))  # คลิกภาพ = เปิดดูไฟล์เต็ม
    _thumb_labels[path] = thumb
    _apply_thumbnail(path)

    FlatButton(row, "ลบ", lambda p=path: remove_file(p), small_font, BG_WHITE, RED, RED_HOVER,
               padx=10, pady=3).pack(side="right")
    info = tk.Frame(row, bg=BG_WHITE)
    info.pack(side="left", fill="x", expand=True, padx=(12, 8))
    tk.Label(info, text=ellipsize(os.path.basename(path), sub_font, FILE_NAME_MAX_PX),
             font=sub_font, fg=TEXT_MAIN, bg=BG_WHITE, anchor="w").pack(anchor="w")
    tk.Label(info, text=file_meta(path), font=small_font, fg=TEXT_SUB, bg=BG_WHITE,
             anchor="w").pack(anchor="w")

def _fit_file_list():
    # กันหน้าต่างล้นจอ: ถ้ารายการไฟล์ยาวจนหน้าต่างจะสูงเกินพื้นที่จอที่ใช้ได้
    # ให้จำกัดความสูงรายการแล้วเลื่อนดูได้แทน (ใช้ wm maxsize = พื้นที่จอหลังหักแถบเมนู/Dock แล้ว)
    if not selected_files:
        _keep_on_screen()
        return
    root.update_idletasks()
    natural = file_list.winfo_reqheight()
    base = root.winfo_reqheight() - int(file_canvas.cget("height"))
    usable = root.wm_maxsize()[1] - 8
    one_row = THUMB_SIZE + 8
    height = min(natural, max(one_row, usable - base))
    file_canvas.configure(height=height)
    if natural > height:
        file_scroll.pack(side="right", fill="y")
    else:
        file_scroll.pack_forget()
        file_canvas.yview_moveto(0)
    _keep_on_screen()

def _on_list_wheel(event):
    # เลื่อนรายการไฟล์ด้วยล้อเมาส์/ทัชแพด เฉพาะตอนเมาส์อยู่เหนือรายการ และรายการยาวเกินช่อง
    if not file_scroll.winfo_ismapped() or not event.delta:
        return
    try:
        widget = root.winfo_containing(event.x_root, event.y_root)
    except (KeyError, tk.TclError):
        return
    if widget is None or not (widget == file_area or str(widget).startswith(str(file_area) + ".")):
        return
    amount = abs(event.delta)
    if amount >= 120:  # Windows ส่งค่าเป็นทวีคูณของ 120 ต่อหนึ่งจังหวะล้อ
        amount //= 120
    step = min(amount, 10) * (-1 if event.delta > 0 else 1)
    file_canvas.yview_scroll(step, "units")

_screen_top_y = None    # ตำแหน่งบนสุดที่วางหน้าต่างได้ (ใต้แถบเมนู)
_visible_bottom = None  # ขอบล่างของพื้นที่จอที่มองเห็นได้ (เหนือ Dock)

def _record_screen_area():
    # เรียกครั้งเดียวหลังหน้าต่างแสดงผล (ตอนนั้นหน้าต่างอยู่บนสุดของจอ)
    global _screen_top_y, _visible_bottom
    _screen_top_y = root.winfo_y()
    _visible_bottom = root.winfo_rooty() + root.wm_maxsize()[1]
    _keep_on_screen()

def _keep_on_screen():
    # ถ้าผู้ใช้ลากหน้าต่างลงไปต่ำ แล้วหน้าต่างสูงขึ้น (เพิ่มไฟล์/ข้อความ error) จนขอบล่างตกจอ ให้เลื่อนกลับขึ้นบนสุด
    if _visible_bottom is None:
        return
    root.update_idletasks()
    if root.winfo_rooty() + root.winfo_reqheight() > _visible_bottom:
        root.geometry(f"+{root.winfo_x()}+{_screen_top_y}")

def _apply_thumbnail(path):
    label = _thumb_labels.get(path)
    if label is None or not label.winfo_exists():
        return
    if path in _thumb_cache:
        img = _thumb_cache[path]
        if img is not None:
            label.config(image=img, text="")
        else:
            ext = os.path.splitext(path)[1].lstrip(".").upper() or "ไฟล์"
            label.config(image="", text=f"📄\n{ext}")  # ไม่มีภาพตัวอย่าง: แสดงชนิดไฟล์แทน
        return
    label.config(image="", text="กำลังโหลด")
    if path not in _thumb_pending:
        # สร้างภาพตัวอย่างบนเธรดแยก หน้าจอจะได้ไม่ค้างตอนไฟล์ใหญ่
        _thumb_pending.add(path)
        threading.Thread(target=_thumb_worker, args=(path,), daemon=True).start()

def _thumb_worker(path):
    png, tmp = make_thumbnail(path, THUMB_SIZE)
    try:
        root.after(0, _thumb_done, path, png, tmp)
    except RuntimeError:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)  # หน้าต่างถูกปิดไปแล้ว

def _thumb_done(path, png, tmp):
    _thumb_pending.discard(path)
    try:
        if path not in selected_files:
            return  # ผู้ใช้ลบไฟล์นี้ไปแล้วระหว่างโหลด
        img = None
        if png:
            try:
                img = tk.PhotoImage(file=png)
                factor = -(-max(img.width(), img.height()) // THUMB_SIZE)  # ปัดขึ้น
                if factor > 1:
                    img = img.subsample(factor)
            except tk.TclError:
                img = None
        _thumb_cache[path] = img
        _apply_thumbnail(path)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)

def on_exit():
    if sending and not messagebox.askyesno(
        "กำลังส่งอีเมล", "ยังส่งอีเมลไม่เสร็จ ต้องการออกจากโปรแกรมเลยหรือไม่?",
        default=messagebox.NO, parent=root,
    ):
        return
    root.destroy()

# --- Send flow ---

def send_email():
    if sending:
        return
    config = load_config()
    to_email = (config.get("to_email") or "").strip()
    cc_emails = config.get("cc_emails") or []
    if not to_email:
        set_status("error", "ไม่พบอีเมลผู้รับ (to_email) ใน config.json")
        return

    try:
        travel_dates_thai, travel_dates_numeric, template_file = build_travel_dates()
    except Exception:
        set_status("error", "วันที่ไม่ถูกต้อง กรุณาเลือกวันที่ใหม่")
        return

    missing = [os.path.basename(p) for p in selected_files if not os.path.exists(p)]
    if missing:
        set_status("error", f"ไม่พบไฟล์แนบ (อาจถูกย้ายหรือลบ): {', '.join(missing)}")
        return

    # ยืนยันก่อนส่งทุกครั้ง กันกดพลาด (ปุ่มเริ่มต้นคือ "ไม่" กด Enter เผลอก็ไม่ส่ง)
    lines = [
        f"ถึง:  {to_email}",
        f"สำเนา:  {', '.join(cc_emails) if cc_emails else '—'}",
        f"วันที่:  {travel_dates_thai}",
    ]
    if selected_files:
        lines.append(f"ไฟล์แนบ ({len(selected_files)} ไฟล์):")
        lines += [f"   • {os.path.basename(p)}" for p in selected_files]
    else:
        lines.append("ไฟล์แนบ:  ไม่มี")
    warnings = []
    if day_count_var.get() == 2:
        d1, d2 = cal1.get_date(), cal2.get_date()
        if d2 <= d1:
            problem = "เป็นวันเดียวกับวันแรก" if d2 == d1 else "อยู่ก่อนวันแรก"
            warnings.append(f"⚠️ วันที่ที่สอง ({format_thai_date(d2)}) {problem}")
    if not selected_files:
        warnings.append("⚠️ ยังไม่ได้แนบไฟล์")
    message = "\n".join(lines)
    if warnings:
        message += "\n\n" + "\n".join(warnings)
    if not messagebox.askyesno("ยืนยันการส่งอีเมล", message + "\n\nต้องการส่งอีเมลนี้ใช่หรือไม่?",
                               default=messagebox.NO, parent=root):
        set_status("idle", "ยกเลิกการส่งแล้ว")
        return

    start_sending()
    threading.Thread(
        target=send_worker,
        args=(to_email, cc_emails, travel_dates_thai, travel_dates_numeric,
              template_file, list(selected_files)),
        daemon=True,
    ).start()

def start_sending():
    # ปิดปุ่มระหว่างส่งเพื่อกันการกดซ้ำ แล้วส่งบนเธรดแยกไม่ให้หน้าจอค้าง
    global sending
    sending = True
    btn_send.config(text="กำลังส่ง…")
    btn_send.set_enabled(False)
    set_status("sending", "กำลังส่งอีเมล… (ครั้งแรกจะเปิดเบราว์เซอร์ให้ล็อกอิน)")

def send_worker(to_email, cc_emails, travel_dates_thai, travel_dates_numeric, template_file, attach_paths):
    # ทำงานบนเธรดแยก — ห้ามแตะ widget ตรงๆ จากฟังก์ชันนี้ ให้ส่งผลผ่าน root.after เท่านั้น
    try:
        service = get_gmail_service()
        html_body = load_template(template_file, travel_dates_thai, travel_dates_numeric)

        message = MIMEMultipart()
        message['to'] = to_email
        if cc_emails:
            message['cc'] = ", ".join(cc_emails)
        message['subject'] = EMAIL_SUBJECT
        message.attach(MIMEText(html_body, 'html'))

        for attach_path in attach_paths:
            content_type, _ = mimetypes.guess_type(attach_path)
            main_type, sub_type = (content_type or 'application/octet-stream').split('/', 1)
            with open(attach_path, 'rb') as f:
                part = MIMEBase(main_type, sub_type)
                part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header('Content-Disposition', 'attachment', filename=os.path.basename(attach_path))
            message.attach(part)

        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        service.users().messages().send(userId="me", body={'raw': raw_message}).execute()
        error = None
    except Exception as e:
        error = str(e)
    try:
        root.after(0, send_done, error, travel_dates_thai)
    except RuntimeError:
        pass  # หน้าต่างถูกปิดไปแล้วระหว่างส่ง

def send_done(error, travel_dates_thai):
    global sending
    sending = False
    btn_send.config(text="ส่งอีเมล")
    btn_send.set_enabled(True)
    if error:
        set_status("error", f"ส่งไม่สำเร็จ: {error}")
    else:
        set_status("success", f"✓ ส่งสำเร็จแล้ว ({travel_dates_thai})")

# --- GUI Setup ---
root = tk.Tk()
root.title("ระบบส่งเมลขออนุมัติเดินทาง")
root.configure(bg="#FFFFFF")
root.resizable(False, False)  # ขนาดหน้าต่างพอดีเนื้อหา

BG_WHITE = "#FFFFFF"
BG_PAGE = "#F5F7FB"          # พื้นหลังหน้าต่าง (การ์ดสีขาวจะได้เด่นขึ้น)
BORDER_GRAY = "#E2E8F0"
TEXT_MAIN = "#1A202C"
TEXT_SUB = "#718096"
ACCENT = "#2563EB"           # น้ำเงินหลัก
ACCENT_HOVER = "#1D4ED8"
ACCENT_DISABLED = "#93C5FD"  # สีปุ่มส่งระหว่างกำลังส่ง
SEG_HOVER = "#EFF6FF"        # hover ของปุ่ม segmented ฝั่งที่ยังไม่ถูกเลือก
BTN_GRAY = "#F7FAFC"
BTN_GRAY_HOVER = "#EDF2F7"
GREEN = "#16A34A"
RED = "#DC2626"
RED_HOVER = "#FEF2F2"

# ฟอนต์: ใช้ Sarabun ถ้ามี ไม่มีก็ใช้ฟอนต์ไทยของระบบ / macOS ฟอนต์ขนาดเดียวกันจะดูเล็กกว่า Windows จึงขยายขึ้น
_families = set(tkfont.families(root))
FONT = next((f for f in ("Sarabun", "Thonburi", "Tahoma", "Leelawadee UI") if f in _families), "TkDefaultFont")
BASE = 13 if sys.platform == "darwin" else 10
header_font = (FONT, BASE + 6, "bold")
sub_font = (FONT, BASE, "bold")
normal_font = (FONT, BASE)
small_font = (FONT, BASE - 1)
tiny_font = (FONT, BASE - 3)

root.configure(bg=BG_PAGE)
main_frame = tk.Frame(root, bg=BG_PAGE, padx=24, pady=20)
main_frame.pack(fill="both", expand=True)

# ตรึงความกว้างขั้นต่ำของเนื้อหา ไม่ให้หน้าต่างกว้างกระโดดตอนสลับโหมด/เลือกไฟล์
tk.Frame(main_frame, bg=BG_PAGE, height=1, width=430).pack()

tk.Label(main_frame, text="ส่งเมลขออนุมัติเดินทาง", font=header_font, fg=TEXT_MAIN, bg=BG_PAGE).pack(anchor="w")
tk.Label(main_frame, text="เลือกวันที่  →  แนบไฟล์  →  ตรวจสอบ  →  ส่ง", font=small_font,
         fg=TEXT_SUB, bg=BG_PAGE).pack(anchor="w", pady=(2, 14))

def make_card(step, title):
    card = tk.Frame(main_frame, bg=BG_WHITE, highlightbackground=BORDER_GRAY, highlightthickness=1, padx=16, pady=14)
    card.pack(fill="x", pady=(0, 10))
    head = tk.Frame(card, bg=BG_WHITE)
    head.pack(fill="x", pady=(0, 10))
    tk.Label(head, text=str(step), font=small_font, fg="white", bg=ACCENT, width=2).pack(side="left")
    tk.Label(head, text=title, font=sub_font, fg=TEXT_MAIN, bg=BG_WHITE).pack(side="left", padx=(8, 0))
    return card

# Section 1: Dates
section_dates = make_card(1, "วันที่เดินทาง")

day_count_var = tk.IntVar(value=2)

seg_frame = tk.Frame(section_dates, bg=BORDER_GRAY, highlightbackground=BORDER_GRAY, highlightthickness=1)
seg_frame.pack(fill="x", pady=(0, 12))
seg_frame.columnconfigure((0, 1), weight=1, uniform="segment")
btn_seg1 = FlatButton(seg_frame, "1 วัน", lambda: set_day_mode(1), sub_font, BG_WHITE, TEXT_SUB, SEG_HOVER, pady=6)
btn_seg2 = FlatButton(seg_frame, "2 วัน", lambda: set_day_mode(2), sub_font, BG_WHITE, TEXT_SUB, SEG_HOVER, pady=6)
btn_seg1.grid(row=0, column=0, sticky="ew")
btn_seg2.grid(row=0, column=1, sticky="ew", padx=(1, 0))  # เว้น 1px ให้เห็นเส้นแบ่งกลาง

date_grid = tk.Frame(section_dates, bg=BG_WHITE)
date_grid.pack(fill="x")
lbl_from = tk.Label(date_grid, text="วันที่", font=normal_font, bg=BG_WHITE, fg=TEXT_SUB, width=8, anchor="w")
lbl_from.grid(row=0, column=0, sticky="w", pady=4)
cal1 = DatePicker(date_grid, font=normal_font, on_change=on_first_date_changed)
cal1.grid(row=0, column=1, pady=4, sticky="w")
lbl_to = tk.Label(date_grid, text="วันที่สอง", font=normal_font, bg=BG_WHITE, fg=TEXT_SUB, width=8, anchor="w")
lbl_to.grid(row=1, column=0, sticky="w", pady=4)
cal2 = DatePicker(date_grid, font=normal_font, on_change=refresh_summary,
                  date=datetime.date.today() + datetime.timedelta(days=1))
cal2.grid(row=1, column=1, pady=4, sticky="w")

# Section 2: Attachment (พร้อมภาพตัวอย่าง กันแนบไฟล์ผิด)
section_file = make_card(2, "ไฟล์แนบเอกสาร")

file_empty = FlatButton(section_file, "＋  เลือกไฟล์แนบ (เลือกได้หลายไฟล์)", select_files,
                        normal_font, BTN_GRAY, TEXT_SUB, BTN_GRAY_HOVER, border=BORDER_GRAY, pady=16)

# รายการไฟล์อยู่ใน Canvas: ปกติสูงพอดีจำนวนไฟล์ ถ้าไฟล์เยอะจนหน้าต่างจะล้นจอจะเลื่อนขึ้นลงได้ (ดู _fit_file_list)
file_area = tk.Frame(section_file, bg=BG_WHITE)
file_canvas = tk.Canvas(file_area, bg=BG_WHITE, highlightthickness=0, bd=0,
                        width=1, height=1, yscrollincrement=12)
file_scroll = tk.Scrollbar(file_area, orient="vertical", command=file_canvas.yview)
file_canvas.configure(yscrollcommand=file_scroll.set)
file_canvas.pack(side="left", fill="both", expand=True)
file_list = tk.Frame(file_canvas, bg=BG_WHITE)  # แถวไฟล์แนบ (สร้างใน render_files)
_file_list_item = file_canvas.create_window(0, 0, window=file_list, anchor="nw")
file_canvas.bind("<Configure>", lambda e: file_canvas.itemconfigure(_file_list_item, width=e.width))
file_list.bind("<Configure>", lambda e: file_canvas.configure(scrollregion=(0, 0, e.width, e.height)))
root.bind_all("<MouseWheel>", _on_list_wheel, add="+")

file_add_row = tk.Frame(section_file, bg=BG_WHITE)
btn_add_more = FlatButton(file_add_row, "＋  เพิ่มไฟล์", select_files, small_font, BTN_GRAY, TEXT_MAIN,
                          BTN_GRAY_HOVER, border=BORDER_GRAY, padx=10, pady=4)
btn_add_more.pack(side="left")
tk.Label(file_add_row, text="คลิกที่ภาพเพื่อเปิดดูไฟล์เต็ม", font=small_font, fg=TEXT_SUB,
         bg=BG_WHITE).pack(side="left", padx=(10, 0))

# Section 3: Summary (สรุปผู้รับ วันที่ และไฟล์แนบก่อนส่ง)
section_summary = make_card(3, "ตรวจสอบก่อนส่ง")
summary_grid = tk.Frame(section_summary, bg=BG_WHITE)
summary_grid.pack(fill="x")

def _summary_row(row, key, value):
    tk.Label(summary_grid, text=key, font=small_font, fg=TEXT_SUB, bg=BG_WHITE,
             width=8, anchor="nw").grid(row=row, column=0, sticky="nw", pady=1)
    lbl = tk.Label(summary_grid, text=value, font=small_font, fg=TEXT_MAIN, bg=BG_WHITE,
                   wraplength=320, justify="left", anchor="w")
    lbl.grid(row=row, column=1, sticky="w", pady=1)
    return lbl

_config = load_config()
_to_text = (_config.get("to_email") or "").strip() or "— (ตั้งค่าใน config.json)"
_cc_list = _config.get("cc_emails") or []
_cc_text = ", ".join(_cc_list) if _cc_list else "—"
_summary_row(0, "ถึง", _to_text)
_summary_row(1, "สำเนา", _cc_text)
summary_dates = _summary_row(2, "วันที่", "—")
summary_file = _summary_row(3, "ไฟล์แนบ", "—")

# Section 4: Send button + inline status
btn_send = FlatButton(main_frame, "ส่งอีเมล", send_email, (FONT, BASE + 2, "bold"),
                      ACCENT, "white", ACCENT_HOVER, disabled_bg=ACCENT_DISABLED, pady=12)
btn_send.pack(fill="x", pady=(6, 0))

status_label = tk.Label(main_frame, text=" ", font=small_font, fg=TEXT_SUB, bg=BG_PAGE,
                        wraplength=420, justify="center")
status_label.pack(fill="x", pady=(8, 0))

bottom = tk.Frame(main_frame, bg=BG_PAGE)
bottom.pack(fill="x", pady=(8, 0))
tk.Label(bottom, text="ส่งผ่าน Gmail API", font=(FONT, BASE - 3), fg="#A0AEC0", bg=BG_PAGE).pack(side="left")
FlatButton(bottom, "ออกจากโปรแกรม", on_exit, small_font, BG_PAGE, TEXT_SUB, BTN_GRAY_HOVER,
           border=BORDER_GRAY, padx=12, pady=4).pack(side="right")

# ปิดหน้าต่าง (ปุ่มแดง) และ Cmd+Q บน macOS ให้ผ่านฟังก์ชันเดียวกัน (เช็กว่ากำลังส่งอยู่ไหม)
root.protocol("WM_DELETE_WINDOW", on_exit)
if sys.platform == "darwin":
    root.createcommand("tk::mac::Quit", on_exit)

# ตั้งค่าเริ่มต้น + เติมสรุปครั้งแรก
render_files()
update_day_mode()

# เปิดหน้าต่างที่ด้านบนกลางจอ ให้มีพื้นที่ด้านล่างมากที่สุด (macOS จะจัดให้อยู่ใต้แถบเมนูเอง)
root.update_idletasks()
root.geometry(f"+{max(0, (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2)}+0")
root.after(400, _record_screen_area)

# ดึงหน้าต่างขึ้นมาด้านหน้า (เปิดจากแอปบน Dock บางครั้งหน้าต่างจะไปอยู่ข้างหลัง)
root.lift()
root.attributes("-topmost", True)
root.after(300, lambda: root.attributes("-topmost", False))
root.focus_force()

root.mainloop()
