# -*- coding: utf-8 -*-
import tkinter as tk
import customtkinter as ctk
import psutil
import pynvml 
import threading
import asyncio
from nebot import AI_Bot

try:
    pynvml.nvmlInit()
    handle = pynvml.nvmlDeviceGetHandleByIndex(0)
    gpu_available = True
except:
    gpu_available = False

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("LLM Discord AI (feat/tts-support) (beta)")
        self.geometry("1000x650")
        self.minsize(1000, 650)
        ctk.set_appearance_mode("dark")
        self.configure(fg_color="#3b4cca") 

        self.bot_running = False
        self.ai_manager = AI_Bot(gui_app=self) 
        self.loop = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.log_view = ctk.CTkTextbox(self, width=350, corner_radius=10)
        self.log_view.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=20, pady=20)
        self.add_log("--- System Ready ---")

        self.right_panel = ctk.CTkFrame(self, fg_color="transparent")
        self.right_panel.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)

        self.info_label = ctk.CTkLabel(self.right_panel, text="Model: waiting to start...", font=("Arial", 16, "bold"))
        self.info_label.pack(pady=5)

        self.status_label = ctk.CTkLabel(self.right_panel, text="Idle", text_color="white", 
                                        fg_color="#2b2b2b", width=250, height=40, corner_radius=12, font=("Arial", 14, "bold"))
        self.status_label.pack(pady=10)
        
        self.queue_label = ctk.CTkLabel(self.right_panel, text="In Queue: 0", font=("Arial", 14, "bold"), text_color="#17a2b8")
        self.queue_label.pack(pady=5)

        self.metrics_label = ctk.CTkLabel(self.right_panel, text="Loading system...", font=("Consolas", 12))
        self.metrics_label.pack(pady=15)

        self.backend_var = ctk.StringVar(value=self.ai_manager.backend)
        self.backend_menu = ctk.CTkOptionMenu(self.right_panel, values=["ollama", "lmstudio"], 
                                              variable=self.backend_var, command=self.on_backend_change)
        self.backend_menu.pack(pady=10, fill="x")

        # Кнопки управления
        self.btn_start = ctk.CTkButton(self.right_panel, text="START BOT", command=self.toggle_bot, 
                                       fg_color="#28a745", hover_color="#218838", height=45)
        self.btn_start.pack(pady=5, fill="x")

        self.btn_stop_gen = ctk.CTkButton(self.right_panel, text="Stop Generation", command=self.stop_generation, 
                                          fg_color="#ffc107", text_color="black", hover_color="#e0a800", height=35)
        self.btn_stop_gen.pack(pady=5, fill="x")
        
        self.btn_clear_q = ctk.CTkButton(self.right_panel, text="Clear Queue", command=self.clear_queue, 
                                         fg_color="#dc3545", hover_color="#a71d2a",height=35)
        self.btn_clear_q.pack(pady=5, fill="x")

        self.btn_new_chat = ctk.CTkButton(self.right_panel, text="Reset Memory", command=self.clear_history, 
                                          fg_color="#dc3545", hover_color="#a71d2a", height=35)
        self.btn_new_chat.pack(pady=5, fill="x")

        self.update_metrics()

    def add_log(self, text):
        self.log_view.insert("end", f"> {text}\n")
        self.log_view.see("end")
        
    def update_queue_label(self, count):
        self.queue_label.configure(text=f"In Queue: {count}")
        
    def update_model_info(self, model_name, bot_name):
        self.info_label.configure(text=f"Model: {model_name} | Bot: @{bot_name}")

    def update_metrics(self):
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().percent
        gpu_info = "GPU: Not found"
        if gpu_available:
            try:
                info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                util = pynvml.nvmlDeviceGetUtilizationRates(handle)
                temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                gpu_info = f"GPU: {util.gpu}% | VRAM: {info.used//1024**2}MB | {temp}°C"
            except:
                gpu_info = "GPU: Error writing info"
        self.metrics_label.configure(text=f"CPU: {cpu}% | RAM: {ram}%\n{gpu_info}")
        self.after(2000, self.update_metrics)

    def on_backend_change(self, choice):
        if self.ai_manager:
            result = self.ai_manager.change_backend(choice)
            self.add_log(result)
            
            if self.bot_running and self.loop:
                asyncio.run_coroutine_threadsafe(self.refresh_model_label(), self.loop)
                
    async def refresh_model_label(self):
        name = await self.ai_manager.get_model_name()
        self.update_model_info(name, self.ai_manager.bot.user.name)

    def stop_generation(self):
        if self.ai_manager:
            self.add_log(self.ai_manager.stop_generation())

    def clear_queue(self):
        if self.ai_manager:
            self.add_log(self.ai_manager.clear_queue())

    def clear_history(self):
        if self.ai_manager:
            self.add_log(self.ai_manager.clear_all_history())

    def toggle_bot(self):
        if not self.bot_running:
            self.add_log("Starting bot...")
            
            self.ai_manager = AI_Bot(gui_app=self)
            
            self.ai_manager.backend = self.backend_var.get()
            self.ai_manager._setup_client()

            self.loop = asyncio.new_event_loop()
            threading.Thread(target=self.run_bot_thread, daemon=True).start()
            self.bot_running = True
            self.btn_start.configure(text="STOP BOT", fg_color="#dc3545", hover_color="#a71d2a")
        else:
            self.add_log("Stopping bot...")
            if self.loop and self.ai_manager:
                asyncio.run_coroutine_threadsafe(self.ai_manager.stop_bot(), self.loop)
            self.bot_running = False
            self.btn_start.configure(text="START BOT", fg_color="#28a745", hover_color="#218838")
    def run_bot_thread(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self.ai_manager.start_bot())

if __name__ == "__main__":
    app = App()
    app.mainloop()