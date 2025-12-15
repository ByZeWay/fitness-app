# app/mongo_client.py - ИСПРАВЛЕННАЯ ВЕРСИЯ
from pymongo import MongoClient
from datetime import datetime
import uuid
import json
from bson import json_util
import os
import socket
import time

class FitnessDatabase:
    """Класс для работы с MongoDB"""
    
    def __init__(self, connection_string=None, database_name="fitness_app"):
        """
        Инициализация подключения к MongoDB
        """
        # Получаем параметры подключения
        mongo_host = os.getenv('MONGO_HOST', 'mongodb')
        mongo_port = os.getenv('MONGO_PORT', '27017')
        
        if connection_string is None:
            connection_string = f"mongodb://{mongo_host}:{mongo_port}/"
        
        print(f"🔗 Подключение к MongoDB...")
        print(f"   Хост: {mongo_host}")
        print(f"   Порт: {mongo_port}")
        print(f"   Строка подключения: {connection_string}")
        
        # Проверяем доступность хоста
        if not self._check_host_available(mongo_host, mongo_port):
            print("❌ Хост MongoDB недоступен")
            self.client = None
            self.db = None
            self.collection = None
            return
        
        try:
            # Подключаемся с таймаутами
            self.client = MongoClient(
                connection_string,
                serverSelectionTimeoutMS=10000,
                connectTimeoutMS=10000,
                socketTimeoutMS=10000,
                maxPoolSize=50,
                retryWrites=True
            )
            
            # Проверяем подключение
            print("   Проверка подключения...")
            start_time = time.time()
            self.client.admin.command('ping')
            connect_time = time.time() - start_time
            
            print(f"✅ Подключение установлено за {connect_time:.2f} сек")
            
            self.db = self.client[database_name]
            self.collection = self.db['workouts']
            
            # Проверяем/создаем коллекцию
            if 'workouts' not in self.db.list_collection_names():
                self.db.create_collection('workouts')
                print("✅ Коллекция 'workouts' создана")
            
            # Создаем индексы
            self._create_indexes()
            
            # Тестовое сохранение
            self._test_save()
            
        except Exception as e:
            print(f"❌ Ошибка подключения к MongoDB: {str(e)}")
            self.client = None
            self.db = None
            self.collection = None
    
    def _check_host_available(self, host, port):
        """Проверка доступности хоста"""
        try:
            # Проверяем DNS
            ip = socket.gethostbyname(host)
            print(f"   DNS: {host} -> {ip}")
            
            # Проверяем порт
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            result = sock.connect_ex((host, int(port)))
            sock.close()
            
            if result == 0:
                print(f"   Порт {port}: открыт")
                return True
            else:
                print(f"   Порт {port}: закрыт")
                return False
                
        except Exception as e:
            print(f"   Ошибка проверки хоста: {e}")
            return False
    
    def _create_indexes(self):
        """Создание индексов"""
        try:
            # ВАЖНО: проверяем, что коллекция не None
            if self.collection is None:
                print("⚠️ Коллекция None, индексы не созданы")
                return
            
            indexes = [
                ("created_at", -1),
                ("preferences.target_muscles", 1),
                ("preferences.equipment", 1),
                ("preferences.difficulty", 1),
                ("user_id", 1)
            ]
            
            for field, direction in indexes:
                try:
                    self.collection.create_index([(field, direction)])
                except Exception as e:
                    print(f"   ⚠️ Ошибка индекса {field}: {e}")
            
            print("✅ Индексы созданы/проверены")
            
        except Exception as e:
            print(f"⚠️ Ошибка создания индексов: {e}")
    
    def _test_save(self):
        """Тестовое сохранение"""
        try:
            if self.db is None:
                print("⚠️ База данных None, тест не выполнен")
                return
                
            test_doc = {
                "_id": "test_" + str(uuid.uuid4()),
                "created_at": datetime.utcnow(),
                "test": True,
                "message": "Тестовое подключение"
            }
            
            test_collection = self.db['test_connection']
            test_collection.insert_one(test_doc)
            print("✅ Тестовое сохранение успешно")
            
        except Exception as e:
            print(f"⚠️ Тестовое сохранение не удалось: {e}")
    
    def is_connected(self):
        """Проверка подключения"""
        return self.collection is not None
    
    def save_workout(self, workout_data, preferences=None, user_id=None):
        """
        Сохранение тренировки в базу данных
        
        Args:
            workout_data: список упражнений
            preferences: словарь предпочтений пользователя
            user_id: идентификатор пользователя (опционально)
        
        Returns:
            str: ID сохраненной тренировки или None при ошибке
        """
        # ИСПРАВЛЕНО: проверяем на None, а не bool()
        if self.collection is None:
            print("⚠️ MongoDB не подключена, тренировка не сохранена")
            return None
        
        try:
            # Рассчитываем статистику
            avg_similarity = 0
            if workout_data and len(workout_data) > 0:
                similarities = [ex.get('similarity', 0) for ex in workout_data]
                avg_similarity = sum(similarities) / len(similarities)
            
            workout_document = {
                "_id": str(uuid.uuid4()),
                "created_at": datetime.utcnow(),
                "exercises": workout_data,
                "stats": {
                    "total_exercises": len(workout_data),
                    "avg_similarity": avg_similarity,
                    "unique_body_parts": len(set(ex.get('bodyPart', '') for ex in workout_data)),
                    "unique_targets": len(set(ex.get('target', '') for ex in workout_data))
                }
            }
            
            # Добавляем предпочтения если есть
            if preferences:
                workout_document["preferences"] = preferences
            
            # Добавляем user_id если есть
            if user_id:
                workout_document["user_id"] = user_id
            
            # Сохраняем в базу
            result = self.collection.insert_one(workout_document)
            
            print(f"✅ Тренировка сохранена в MongoDB")
            print(f"   ID: {workout_document['_id']}")
            print(f"   Упражнений: {len(workout_data)}")
            print(f"   Средняя схожесть: {avg_similarity:.2f}")
            
            return workout_document['_id']
            
        except Exception as e:
            print(f"❌ Ошибка сохранения тренировки: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_workout(self, workout_id):
        """
        Получение тренировки по ID
        
        Args:
            workout_id: ID тренировки
        
        Returns:
            dict: данные тренировки или None
        """
        # ИСПРАВЛЕНО: проверяем на None
        if self.collection is None:
            return None
        
        try:
            workout = self.collection.find_one({"_id": workout_id})
            if workout:
                # Конвертируем ObjectId в строку (если это ObjectId)
                if "_id" in workout:
                    workout["_id"] = str(workout["_id"])
                # Конвертируем datetime в строку
                if "created_at" in workout:
                    workout["created_at"] = workout["created_at"].isoformat()
            return workout
        except Exception as e:
            print(f"❌ Ошибка получения тренировки: {e}")
            return None
    
    def get_recent_workouts(self, limit=10):
        """
        Получение последних тренировок
        
        Args:
            limit: количество тренировок
        
        Returns:
            list: список последних тренировок
        """
        # ИСПРАВЛЕНО: проверяем на None
        if self.collection is None:
            return []
        
        try:
            workouts = list(self.collection.find()
                          .sort("created_at", -1)
                          .limit(limit))
            
            # Конвертируем ObjectId и datetime
            for workout in workouts:
                if "_id" in workout:
                    workout["_id"] = str(workout["_id"])
                if "created_at" in workout:
                    workout["created_at"] = workout["created_at"].isoformat()
            
            return workouts
        except Exception as e:
            print(f"❌ Ошибка получения тренировок: {e}")
            return []
    
    def get_workout_stats(self):
        """
        Получение статистики по всем тренировкам
        
        Returns:
            dict: статистика
        """
        # ИСПРАВЛЕНО: проверяем на None
        if self.collection is None:
            return {}
        
        try:
            total_workouts = self.collection.count_documents({})
            
            # Агрегация по сложности
            difficulty_stats = []
            try:
                difficulty_stats = list(self.collection.aggregate([
                    {"$group": {
                        "_id": "$preferences.difficulty",
                        "count": {"$sum": 1},
                        "avg_exercises": {"$avg": "$stats.total_exercises"}
                    }}
                ]))
            except:
                pass  # Игнорируем если нет данных
            
            # Самые популярные целевые мышцы
            popular_targets = []
            try:
                pipeline = [
                    {"$unwind": "$preferences.target_muscles"},
                    {"$group": {
                        "_id": "$preferences.target_muscles",
                        "count": {"$sum": 1}
                    }},
                    {"$sort": {"count": -1}},
                    {"$limit": 5}
                ]
                popular_targets = list(self.collection.aggregate(pipeline))
            except:
                pass  # Игнорируем если нет данных
            
            return {
                "total_workouts": total_workouts,
                "difficulty_stats": difficulty_stats,
                "popular_targets": popular_targets,
                "last_updated": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            print(f"❌ Ошибка получения статистики: {e}")
            return {}
    
    def export_workouts(self, format='json', limit=100):
        """
        Экспорт тренировок в разных форматах
        
        Args:
            format: формат экспорта ('json', 'list')
            limit: максимальное количество
        
        Returns:
            данные в указанном формате
        """
        # ИСПРАВЛЕНО: проверяем на None
        if self.collection is None:
            return None
        
        try:
            workouts = list(self.collection.find()
                          .sort("created_at", -1)
                          .limit(limit))
            
            if format == 'json':
                return json.dumps(workouts, default=json_util.default, indent=2)
            elif format == 'list':
                return workouts
            else:
                return None
                
        except Exception as e:
            print(f"❌ Ошибка экспорта тренировок: {e}")
            return None
    
    def cleanup_old_workouts(self, days_old=30):
        """
        Очистка старых тренировок
        
        Args:
            days_old: удалить тренировки старше N дней
        
        Returns:
            int: количество удаленных записей
        """
        # ИСПРАВЛЕНО: проверяем на None
        if self.collection is None:
            return 0
        
        try:
            cutoff_date = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            from datetime import timedelta
            cutoff_date -= timedelta(days=days_old)
            
            result = self.collection.delete_many({
                "created_at": {"$lt": cutoff_date}
            })
            
            print(f"✅ Удалено {result.deleted_count} старых тренировок")
            return result.deleted_count
            
        except Exception as e:
            print(f"❌ Ошибка очистки тренировок: {e}")
            return 0
    
    def close(self):
        """Закрытие подключения к MongoDB"""
        if self.client is not None:
            self.client.close()
            print("✅ Подключение к MongoDB закрыто")

# Глобальный экземпляр с проверкой
print("=" * 50)
print("ИНИЦИАЛИЗАЦИЯ MONGODB КЛИЕНТА")
print("=" * 50)
db_client = FitnessDatabase()

# Проверяем подключение
if db_client.is_connected():
    print("✅ MongoDB клиент успешно инициализирован")
else:
    print("❌ MongoDB клиент не инициализирован")
print("=" * 50)