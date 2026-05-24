# -*- coding: utf-8 -*-
import discord
from discord.ext import commands
from openai import AsyncOpenAI
import json
import asyncio
import base64
import httpx
import re

class AI_Bot:
    def __init__(self, config_path="config.json", gui_app=None):
        self.gui = gui_app
        self.chat_histories = {} 
        with open(config_path, "r", encoding="utf-8") as f:
            self.config = json.load(f)

        self.memory_cfg = self.config.get("memory", {})
        self.generation_cfg = self.config.get("generation", {})
        self.discord_cfg = self.config.get("discord", {})
        self.messages_cfg = self.config.get("messages", {})

        self.waiting_queue = []
        self.is_processing = False
        self.active_tasks = set() 

        self.token = self.config.get("discord_token")
        self.prefix = self.config.get("prefix", "/")

        self.backend = self.config.get("backend", "ollama")
        
        self.waiting_queue = []
        self.is_processing = False
        self.current_gen_task = None

        self._setup_client()

        intents = discord.Intents.default()
        intents.message_content = True
        self.bot = commands.Bot(command_prefix=self.prefix, intents=intents)
        self.setup_events()

    def _setup_client(self):
        """Initializing the OpenAI client depending on the backend"""
        if self.backend == "lmstudio":
            self.api_url = self.config.get("lm_studio_url")
            api_key = "lm-studio"
        else:
            self.api_url = self.config.get("ollama_url")
            api_key = "ollama"

        self.ai_client = AsyncOpenAI(
            base_url=self.api_url,
            api_key=api_key
        )

    def change_backend(self, new_backend):
        """Changing the backend, clearing history and resetting queues"""
        self.backend = new_backend
        self._setup_client()
        self.clear_all_history()
        self.clear_queue()
        self.stop_generation()
        return f"Successfully switched to {new_backend.upper()}"

    def stop_generation(self):
        """Canceling the current generation task"""
        if self.active_tasks:
            for task in self.active_tasks:
                if not task.done():
                    task.cancel()
            self.active_tasks.clear()
            return "Stopping current generation..."
        return "No active generation."

    def clear_queue(self):
        """Clearing all pending requests in the queue"""
        self.waiting_queue.clear()
        if self.gui:
            self.gui.update_queue_label(0)
        return "Queue cleared."


    def clear_all_history(self):
        self.chat_histories.clear()
        if self.gui: self.gui.add_log("--- Queue cleared ---")
        return "Conversation history deleted."

    async def get_model_name(self):
        try:
            models = await self.ai_client.models.list()
            if models.data:
                return models.data[0].id.split('/')[-1].split('\\')[-1]
            return "Model not loaded"
        except:
            return "Local Model"

    def setup_events(self):
        @self.bot.event
        async def on_ready():
            model_name = await self.get_model_name()
            try:
                synced = await self.bot.tree.sync()
                log_msg = f"Synced commands: {len(synced)}"
            except Exception as e:
                log_msg = f"Error syncing commands: {e}"

            if self.gui:
                self.gui.add_log(f"Bot {self.bot.user.name} is online!")
                self.gui.add_log(log_msg)
                self.gui.update_model_info(model_name, self.bot.user.name)

        @self.bot.tree.command(name="model", description="Find out the current AI model")
        async def model_slash(interaction: discord.Interaction):
            name = await self.get_model_name()
            await interaction.response.send_message(f"The model is running on the device: `{name}`")

        @self.bot.event
        async def on_message(message):
            if message.author == self.bot.user: return
            await self.bot.process_commands(message)

            if not message.content.startswith(self.prefix):
                if ((self.discord_cfg.get("allow_mentions", True) and self.bot.user.mentioned_in(message)) or 
                    (self.discord_cfg.get("allow_dm", True) and isinstance(message.channel, discord.DMChannel))):
                    
                    prompt = message.content.replace(f'<@{self.bot.user.id}>', '').strip()
                    
                    if self.gui:
                        self.gui.add_log(f"Request from: {message.author.name}")
                    
                    self.waiting_queue.append({
                        "message": message,
                        "prompt": prompt,
                        "attachments": message.attachments
                    })
                    
                    if self.gui:
                        self.gui.update_queue_label(len(self.waiting_queue))

                    if not self.is_processing:
                        asyncio.create_task(self.process_queue())

    async def process_queue(self):
        """Processes requests taking into account the limit of simultaneous generations"""
        self.is_processing = True
        
        queue_cfg = self.config.get("queue", {})
        max_concurrent = queue_cfg.get("max_concurrent_generations", 1)

        while self.waiting_queue or self.active_tasks:
            
            while self.waiting_queue and len(self.active_tasks) < max_concurrent:
                req = self.waiting_queue.pop(0)
                
                if self.gui:
                    self.gui.update_queue_label(len(self.waiting_queue))
                
                task = asyncio.create_task(
                    self.process_ai_request(req["message"], req["prompt"], req["attachments"])
                )
                self.active_tasks.add(task)

            if self.active_tasks:
                done, pending = await asyncio.wait(
                    self.active_tasks, 
                    timeout=0.5, 
                    return_when=asyncio.FIRST_COMPLETED
                )
                self.active_tasks = pending 
                
                for t in done:
                    try:
                        t.result()
                    except asyncio.CancelledError:
                        if self.gui: self.gui.add_log("⚠️ Generation was cancelled.")
                    except Exception as e:
                        if self.gui: self.gui.add_log(f"Error in task: {e}")

        self.is_processing = False
        if self.gui:
            self.gui.status_label.configure(text="Idle", fg_color="#2b2b2b")
        
        self.is_processing = False

    async def process_ai_request(self, message, prompt, attachments):
        if self.gui:
            self.gui.status_label.configure(text="Generation...", fg_color="orange")

        user_id = str(message.author.id)
        user_name = message.author.name
        system = self.config.get("system_prompt", "")

        if user_id not in self.chat_histories:
            self.chat_histories[user_id] = []
            if system:
                self.chat_histories[user_id].append({"role": "system", "content": system})

        content = []
        text_val = f"[{user_name}]: {prompt}" if prompt else f"[{user_name}]: (send image)"
        content.append({"type": "text", "text": text_val})

        has_image = False
        for attach in attachments:
            if any(attach.filename.lower().endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.webp']):
                async with httpx.AsyncClient() as client:
                    resp = await client.get(attach.url)
                    b64 = base64.b64encode(resp.content).decode('utf-8')
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{b64}"}
                    })
                    has_image = True

        safe_name = re.sub(r'[^a-zA-Z0-9_-]', '', user_name)
        if not safe_name: 
            safe_name = "User"

        self.chat_histories[user_id].append({
            "role": "user", 
            "name": safe_name, 
            "content": content
        })
        
        limit = self.memory_cfg.get("image_history_limit") if has_image else self.memory_cfg.get("history_limit")

        # Trim stored history to limit, preserving system prompt
        history = self.chat_histories[user_id]
        system_msgs = [m for m in history if m["role"] == "system"]
        non_system = [m for m in history if m["role"] != "system"]
        if len(non_system) > limit:
            non_system = non_system[-limit:]
        self.chat_histories[user_id] = system_msgs + non_system

        context = self.chat_histories[user_id]

        async def fetch_response():
            return await self.ai_client.chat.completions.create(
                model=self.config.get("model_name", "local-model"),
                messages=context,
                max_tokens=self.generation_cfg["max_tokens"],
                temperature=self.generation_cfg["temperature"],
                stream=self.generation_cfg.get("stream")
            )

        if self.discord_cfg.get("typing_indicator"):
            async with message.channel.typing():
                response = await fetch_response()
        else:
            response = await fetch_response()

        answer = response.choices[0].message.content
        if not answer: 
            answer = self.messages_cfg.get("empty_answer", "⚠️ Empty answer")

        self.chat_histories[user_id].append({"role": "assistant", "content": answer})
        await message.reply(answer)

    async def start_bot(self):
        await self.bot.start(self.token)

    async def stop_bot(self):
        self.stop_generation() 
        await self.bot.close()  