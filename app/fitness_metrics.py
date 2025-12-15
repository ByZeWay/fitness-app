# app/fitness_metrics.py
from prometheus_client import start_http_server, Counter, Gauge, Histogram, Summary, generate_latest
import time
import threading
from datetime import datetime
import json

# Создаем метрики
RECOMMENDATION_REQUESTS = Counter(
    'fitness_recommendation_requests_total',
    'Total number of recommendation requests',
    ['status', 'difficulty']
)

WORKOUT_GENERATIONS = Counter(
    'fitness_workout_generations_total',
    'Total number of workout generations',
    ['num_exercises']
)

EXPORT_REQUESTS = Counter(
    'fitness_export_requests_total',
    'Total number of export requests',
    ['format']
)

ACTIVE_USERS = Gauge(
    'fitness_active_users',
    'Number of active users in the last 5 minutes'
)

RECOMMENDATION_DURATION = Histogram(
    'fitness_recommendation_duration_seconds',
    'Duration of recommendation generation',
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0]
)

WORKOUT_QUALITY = Gauge(
    'fitness_workout_quality_score',
    'Quality score of generated workouts (0-1)'
)

MODEL_LOAD_TIME = Gauge(
    'fitness_model_load_time_seconds',
    'Time taken to load ML model'
)

RECOMMENDATION_SIMILARITY = Summary(
    'fitness_recommendation_similarity',
    'Similarity score of recommendations'
)

# Класс для управления метриками
class FitnessMetrics:
    def __init__(self, port=8000):
        self.port = port
        self.user_sessions = {}
        self.metrics_thread = None
        
    def start_metrics_server(self):
        """Запуск сервера метрик в отдельном потоке"""
        def run_server():
            start_http_server(self.port)
            print(f"✅ Prometheus metrics server started on port {self.port}")
            while True:
                time.sleep(60)
                self._cleanup_old_sessions()
        
        self.metrics_thread = threading.Thread(target=run_server, daemon=True)
        self.metrics_thread.start()
    
    def track_recommendation(self, status='success', difficulty='intermediate', duration=None, similarity=None):
        """Трекинг запроса рекомендаций"""
        RECOMMENDATION_REQUESTS.labels(status=status, difficulty=difficulty).inc()
        
        if duration is not None:
            RECOMMENDATION_DURATION.observe(duration)
        
        if similarity is not None:
            RECOMMENDATION_SIMILARITY.observe(similarity)
    
    def track_workout_generation(self, num_exercises, quality_score):
        """Трекинг генерации тренировки"""
        WORKOUT_GENERATIONS.labels(num_exercises=str(num_exercises)).inc()
        WORKOUT_QUALITY.set(quality_score)
    
    def track_export(self, export_format):
        """Трекинг экспорта"""
        EXPORT_REQUESTS.labels(format=export_format).inc()
    
    def track_user_activity(self, user_id):
        """Трекинг активности пользователя"""
        self.user_sessions[user_id] = datetime.now()
        self._update_active_users()
    
    def track_model_load(self, load_time):
        """Трекинг загрузки модели"""
        MODEL_LOAD_TIME.set(load_time)
    
    def _update_active_users(self):
        """Обновление счетчика активных пользователей"""
        cutoff = datetime.now().timestamp() - 300  # 5 минут
        active_count = sum(
            1 for ts in self.user_sessions.values() 
            if ts.timestamp() > cutoff
        )
        ACTIVE_USERS.set(active_count)
    
    def _cleanup_old_sessions(self):
        """Очистка старых сессий"""
        cutoff = datetime.now().timestamp() - 3600  # 1 час
        to_remove = [
            user_id for user_id, ts in self.user_sessions.items()
            if ts.timestamp() < cutoff
        ]
        for user_id in to_remove:
            del self.user_sessions[user_id]
    
    def get_metrics_info(self):
        """Информация о метриках - ИСПРАВЛЕННАЯ ВЕРСИЯ"""
        try:
            # Получаем значения метрик безопасным способом
            metrics_info = {
                'active_users': ACTIVE_USERS._value.get() if hasattr(ACTIVE_USERS._value, 'get') else 0,
                'model_load_time': MODEL_LOAD_TIME._value.get() if hasattr(MODEL_LOAD_TIME._value, 'get') else 0,
                'workout_quality': WORKOUT_QUALITY._value.get() if hasattr(WORKOUT_QUALITY._value, 'get') else 0,
                'total_recommendations': self._get_counter_total(RECOMMENDATION_REQUESTS),
                'total_workouts': self._get_counter_total(WORKOUT_GENERATIONS),
                'total_exports': self._get_counter_total(EXPORT_REQUESTS)
            }
            return metrics_info
        except Exception as e:
            print(f"❌ Error getting metrics info: {e}")
            return {
                'active_users': 0,
                'model_load_time': 0,
                'workout_quality': 0,
                'total_recommendations': 0,
                'total_workouts': 0,
                'total_exports': 0
            }
    
    def _get_counter_total(self, counter):
        """Безопасное получение значения счетчика"""
        try:
            if hasattr(counter, '_metrics'):
                # Для счетчиков с лейблами
                total = 0
                for metric in counter._metrics.values():
                    total += metric._value.get()
                return total
            elif hasattr(counter, '_value'):
                # Для простых счетчиков
                return counter._value.get()
            else:
                return 0
        except:
            return 0
    
    def get_metrics_summary(self):
        """Краткая сводка метрик"""
        info = self.get_metrics_info()
        return {
            'active_users': info['active_users'],
            'recommendations': info['total_recommendations'],
            'workouts': info['total_workouts'],
            'exports': info['total_exports']
        }

# Глобальный экземпляр метрик
metrics = FitnessMetrics()