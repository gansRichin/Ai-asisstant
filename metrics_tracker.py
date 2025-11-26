# metrics_tracker.py
import time
import json
import os
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path

class MetricsTracker:
    """Отслеживание метрик производительности и использования NOVA"""
    
    def __init__(self, log_dir: str = "logs"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        self.session_start = None
        self.session_data = {}
        
    def start_session(self, session_id: str):
        """Начало новой сессии пользователя"""
        self.session_start = time.time()
        self.session_data = {
            "session_id": session_id,
            "start_time": datetime.now().isoformat(),
            "messages_count": 0,
            "slots_filled": 0,
            "total_slots": 5,
            "llm_calls": 0,
            "errors": [],
            "success": False,
            "brd_generated": False,
            "published_to_confluence": False
        }
    
    def log_message(self):
        """Логирование сообщения пользователя"""
        if self.session_data:
            self.session_data["messages_count"] += 1
    
    def log_llm_call(self, duration_ms: float):
        """Логирование вызова LLM"""
        if self.session_data:
            self.session_data["llm_calls"] += 1
            if "llm_response_times" not in self.session_data:
                self.session_data["llm_response_times"] = []
            self.session_data["llm_response_times"].append(duration_ms)
    
    def update_slots(self, slots: Dict[str, Optional[str]]):
        """Обновление информации о заполненных слотах"""
        if self.session_data:
            filled = sum(1 for v in slots.values() if v)
            self.session_data["slots_filled"] = filled
            self.session_data["completeness_pct"] = round((filled / 5) * 100, 1)
    
    def log_brd_generation(self, duration_sec: float):
        """Логирование генерации BRD"""
        if self.session_data:
            self.session_data["brd_generated"] = True
            self.session_data["brd_generation_time_sec"] = round(duration_sec, 3)
    
    def log_confluence_publish(self, success: bool):
        """Логирование публикации в Confluence"""
        if self.session_data:
            self.session_data["published_to_confluence"] = success
    
    def log_error(self, error: str):
        """Логирование ошибки"""
        if self.session_data:
            self.session_data["errors"].append({
                "timestamp": datetime.now().isoformat(),
                "error": error
            })
    
    def end_session(self, success: bool = True):
        """Завершение сессии и сохранение метрик"""
        if not self.session_data or not self.session_start:
            return
        
        duration = time.time() - self.session_start
        self.session_data["success"] = success
        self.session_data["end_time"] = datetime.now().isoformat()
        self.session_data["total_duration_sec"] = round(duration, 2)
        
        # Сохранение в файл
        log_file = self.log_dir / f"session_{self.session_data['session_id']}.json"
        with open(log_file, "w", encoding="utf-8") as f:
            json.dump(self.session_data, f, ensure_ascii=False, indent=2)
        
        # Добавление в общий лог
        self._append_to_summary()
        
        return self.session_data
    
    def _append_to_summary(self):
        """Добавление сессии в сводный лог"""
        summary_file = self.log_dir / "sessions_summary.jsonl"
        with open(summary_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(self.session_data, ensure_ascii=False) + "\n")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Получение статистики по всем сессиям"""
        summary_file = self.log_dir / "sessions_summary.jsonl"
        if not summary_file.exists():
            return {
                "total_sessions": 0,
                "successful_sessions": 0,
                "success_rate": 0,
                "avg_duration_sec": 0,
                "avg_messages": 0,
                "avg_brd_time_sec": 0
            }
        
        sessions = []
        with open(summary_file, "r", encoding="utf-8") as f:
            for line in f:
                sessions.append(json.loads(line))
        
        if not sessions:
            return {"total_sessions": 0}
        
        successful = [s for s in sessions if s.get("success")]
        brd_times = [s.get("brd_generation_time_sec", 0) for s in sessions if s.get("brd_generated")]
        
        return {
            "total_sessions": len(sessions),
            "successful_sessions": len(successful),
            "success_rate": round(len(successful) / len(sessions) * 100, 1),
            "avg_duration_sec": round(sum(s.get("total_duration_sec", 0) for s in sessions) / len(sessions), 2),
            "avg_messages": round(sum(s.get("messages_count", 0) for s in sessions) / len(sessions), 1),
            "avg_brd_time_sec": round(sum(brd_times) / len(brd_times), 3) if brd_times else 0,
            "avg_completeness_pct": round(sum(s.get("completeness_pct", 0) for s in sessions) / len(sessions), 1),
            "confluence_publishes": sum(1 for s in sessions if s.get("published_to_confluence"))
        }


def measure_time(func, *args, **kwargs):
    """Декоратор для измерения времени выполнения функции"""
    start = time.perf_counter()
    result = func(*args, **kwargs)
    end = time.perf_counter()
    return {
        "result": result,
        "elapsed_seconds": round(end - start, 3)
    }
