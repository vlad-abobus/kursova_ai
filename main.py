import logging
import queue
import threading
import traceback

import customtkinter as ctk

from core.planner import CourseworkPlanner
from core.writer import AgenticWriter
from utils.api_budget import reset_budget
from utils.state_manager import StateManager
from utils.docx_exporter import DocxExporter
from utils.counter import increment_visit_count, get_visit_count

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

log_queue = queue.Queue()


class QueueHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.setFormatter(logging.Formatter("%(message)s"))

    def emit(self, record):
        log_queue.put(("log", record.levelname, self.format(record)))


root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)
root_logger.addHandler(QueueHandler())

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

LANG_DISPLAY = {"uk": "Українська", "ru": "Русский", "kz": "Қазақша"}
LANG_CODE = {"Українська": "uk", "Русский": "ru", "Қазақша": "kz"}


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Генератор курсової роботи")
        self.geometry("1100x700")
        self.minsize(900, 550)

        self.worker_thread = None
        self.stop_polling = False
        self._ui_refs = {}

        self._build_ui()
        self._update_visit_counter()
        self.after(100, self._poll_queue)

    def _ui(self, key):
        import config as cfg
        return cfg.LANG[cfg.LANGUAGE]["ui"].get(key, key)

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=0, minsize=360)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(self, corner_radius=10)
        left.grid(row=0, column=0, sticky="nsew", padx=(10, 5), pady=10)
        left.grid_rowconfigure(8, weight=1)

        right = ctk.CTkFrame(self, corner_radius=10)
        right.grid(row=0, column=1, sticky="nsew", padx=(5, 10), pady=10)
        right.grid_rowconfigure(2, weight=1)
        right.grid_columnconfigure(0, weight=1)

        self._build_left(left)
        self._build_right(right)
        self._refresh_ui()

    def _build_left(self, parent):
        self._ui_refs["left_title"] = ctk.CTkLabel(
            parent, font=ctk.CTkFont(size=16, weight="bold"))
        self._ui_refs["left_title"].grid(row=0, column=0, pady=(15, 10), padx=15, sticky="w")

        self._ui_refs["lang_label"] = ctk.CTkLabel(parent, anchor="w")
        self._ui_refs["lang_label"].grid(row=1, column=0, padx=15, pady=(5, 0), sticky="ew")

        import config as cfg
        initial_label = LANG_DISPLAY.get(cfg.LANGUAGE, "Русский")
        self.lang_var = ctk.StringVar(value=cfg.LANGUAGE)
        self.lang_menu = ctk.CTkComboBox(
            parent, values=["Українська", "Русский", "Қазақша"],
            command=self._on_language_change)
        self.lang_menu.set(initial_label)
        self.lang_menu.grid(row=2, column=0, padx=15, pady=(0, 10), sticky="ew")

        self._ui_refs["topic_label"] = ctk.CTkLabel(parent, anchor="w")
        self._ui_refs["topic_label"].grid(row=3, column=0, padx=15, pady=(5, 0), sticky="ew")
        self.topic_entry = ctk.CTkEntry(parent)
        self.topic_entry.grid(row=4, column=0, padx=15, pady=(0, 10), sticky="ew")

        self._ui_refs["req_label"] = ctk.CTkLabel(parent, anchor="w")
        self._ui_refs["req_label"].grid(row=5, column=0, padx=15, pady=(5, 0), sticky="ew")
        self.req_entry = ctk.CTkEntry(parent)
        self.req_entry.grid(row=6, column=0, padx=15, pady=(0, 10), sticky="ew")

        self._ui_refs["words_label"] = ctk.CTkLabel(parent, anchor="w")
        self._ui_refs["words_label"].grid(row=7, column=0, padx=15, pady=(5, 0), sticky="ew")
        self.words_var = ctk.DoubleVar(value=15000)
        words_frame = ctk.CTkFrame(parent, fg_color="transparent")
        words_frame.grid(row=8, column=0, padx=15, pady=(0, 10), sticky="ew")
        words_frame.grid_columnconfigure(0, weight=1)
        words_slider = ctk.CTkSlider(words_frame, from_=5000, to=30000,
                                      number_of_steps=25,
                                      variable=self.words_var,
                                      command=self._on_words_change)
        words_slider.grid(row=0, column=0, sticky="ew")
        self.words_label = ctk.CTkLabel(words_frame, text="15000", width=50)
        self.words_label.grid(row=0, column=1, padx=(10, 0))

        self._ui_refs["btn_plan"] = ctk.CTkButton(
            parent, command=self._on_generate_plan)
        self._ui_refs["btn_plan"].grid(row=9, column=0, padx=15, pady=(5, 5), sticky="ew")

        self._ui_refs["btn_write"] = ctk.CTkButton(
            parent, command=self._on_start_writing)
        self._ui_refs["btn_write"].grid(row=10, column=0, padx=15, pady=5, sticky="ew")

        self._ui_refs["btn_export"] = ctk.CTkButton(
            parent, command=self._on_export_docx)
        self._ui_refs["btn_export"].grid(row=11, column=0, padx=15, pady=(5, 5), sticky="ew")

        self._ui_refs["visit_counter"] = ctk.CTkLabel(
            parent, anchor="w", font=ctk.CTkFont(size=11))
        self._ui_refs["visit_counter"].grid(row=12, column=0, padx=15, pady=(0, 15), sticky="ew")

    def _build_right(self, parent):
        self._ui_refs["right_title"] = ctk.CTkLabel(
            parent, font=ctk.CTkFont(size=16, weight="bold"))
        self._ui_refs["right_title"].grid(row=0, column=0, pady=(15, 5), padx=15, sticky="w")

        self.log_box = ctk.CTkTextbox(parent, state="disabled", wrap="word")
        self.log_box.tag_config("red", foreground="#FF5555")
        self.log_box.grid(row=1, column=0, padx=15, pady=(0, 10), sticky="nsew")

        self.progress = ctk.CTkProgressBar(parent)
        self.progress.grid(row=2, column=0, padx=15, pady=(0, 15), sticky="ew")
        self.progress.set(0)

    def _refresh_ui(self):
        for key in ("left_title", "right_title", "lang_label", "topic_label",
                     "req_label", "words_label", "btn_plan", "btn_write", "btn_export"):
            widget = self._ui_refs.get(key)
            if widget:
                try:
                    widget.configure(text=self._ui(key))
                except Exception:
                    pass
        self.topic_entry.configure(placeholder_text=self._ui("placeholder_topic"))
        self.req_entry.configure(placeholder_text=self._ui("placeholder_req"))

    def _update_visit_counter(self):
        count = get_visit_count()
        self._ui_refs["visit_counter"].configure(
            text=f"{self._ui('visit_count')} {count}")
        increment_visit_count()

    def _on_language_change(self, choice):
        code = LANG_CODE.get(choice, "ru")
        self.lang_var.set(code)
        import config as cfg
        cfg.LANGUAGE = code
        self._refresh_ui()

    def _on_words_change(self, value):
        val = int(float(value))
        self.words_label.configure(text=str(val))

    def _poll_queue(self):
        if self.stop_polling:
            return
        try:
            while True:
                item = log_queue.get_nowait()
                self._process_item(item)
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _process_item(self, item):
        typ = item[0]
        if typ == "log":
            _, level, msg = item
            self._append_log(msg, level)
        elif typ == "progress":
            _, sub_title, current, total = item
            val = current / total if total > 0 else 0
            self.progress.set(val)
            done_label = self._ui("progress_done")
            self._append_log(f"[{current}/{total}] {sub_title} {done_label}", "INFO")
        elif typ == "done":
            self._append_log(self._ui("generation_done"), "INFO")
            self.btn_write.configure(state="normal")
        elif typ == "error":
            _, msg = item
            self._append_log(msg, "ERROR")
            self.btn_write.configure(state="normal")

    def _append_log(self, msg, level="INFO"):
        tag = "red" if level == "ERROR" else None
        self.log_box.configure(state="normal")
        self.log_box.insert("end", msg + "\n", tag)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _on_generate_plan(self):
        topic = self.topic_entry.get().strip()
        if not topic:
            self._append_log(self._ui("error_no_topic"), "ERROR")
            return
        requirements = self.req_entry.get().strip()

        import config as cfg
        cfg.LANGUAGE = self.lang_var.get()

        self._ui_refs["btn_plan"].configure(state="disabled")
        self._append_log(self._ui("generating_plan"), "INFO")

        def task():
            try:
                planner = CourseworkPlanner()
                plan = planner.generate_plan(topic, requirements)
                planner.save_plan(plan)
                log_queue.put(("log", "INFO", self._ui("plan_saved")))
            except Exception as e:
                log_queue.put(("log", "ERROR", f"{self._ui('error_plan')} {e}"))
            finally:
                self.after(0, lambda: self._ui_refs["btn_plan"].configure(state="normal"))

        threading.Thread(target=task, daemon=True).start()

    def _on_start_writing(self):
        if self.worker_thread and self.worker_thread.is_alive():
            self._append_log(self._ui("generation_running"), "ERROR")
            return

        import config as cfg
        cfg.LANGUAGE = self.lang_var.get()
        cfg.WORDS_PER_SECTION = max(300, int(float(self.words_var.get())) // 16)
        reset_budget()

        try:
            sm = StateManager("progress.json")
        except FileNotFoundError as e:
            self._append_log(str(e), "ERROR")
            return

        self._ui_refs["btn_write"].configure(state="disabled")
        self.progress.set(0)
        writer = AgenticWriter(sm)

        def progress_cb(sub_title, current, total):
            log_queue.put(("progress", sub_title, current, total))

        def task():
            try:
                writer.run(progress_callback=progress_cb)
                log_queue.put(("done",))
            except Exception as e:
                tb = traceback.format_exc()
                log_queue.put(("error", f"{self._ui('error_generating')} {e}\n{tb}"))

        self.worker_thread = threading.Thread(target=task, daemon=True)
        self.worker_thread.start()

    def _on_export_docx(self):
        import config as cfg
        cfg.LANGUAGE = self.lang_var.get()

        self._append_log(self._ui("exporting"), "INFO")
        try:
            exporter = DocxExporter("progress.json")
            saved_path = exporter.export()
            self._append_log(self._ui("exported").format(filename=saved_path), "INFO")
        except Exception as e:
            self._append_log(f"{self._ui('error_export')} {e}", "ERROR")

    def on_closing(self):
        self.stop_polling = True
        self.destroy()


if __name__ == "__main__":
    app = App()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
