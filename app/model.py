import joblib
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
import json
import os

class FitnessRecommender:
    """Модель для рекомендации упражнений"""
    
    def __init__(self, model_path='models/fitness_model_production.joblib'):
        """Загрузка модели"""
        try:
            # Проверяем существование файла
            if not os.path.exists(model_path):
                raise FileNotFoundError(f"Файл модели не найден: {model_path}")
            
            model_data = joblib.load(model_path)
            
            self.feature_matrix = model_data['feature_matrix']
            self.exercise_info = model_data['exercise_info']
            self.feature_names = model_data['feature_names']
            
            # Создаем индекс для быстрого поиска
            self.feature_index = {name: idx for idx, name in enumerate(self.feature_names)}
            
            print(f"✅ Модель загружена: {len(self.exercise_info['id'])} упражнений")
            
        except Exception as e:
            print(f"❌ Ошибка загрузки модели: {e}")
            raise
    
    def _normalize_name(self, text):
        """Нормализация названий для поиска признаков"""
        if not text:
            return ""
        return str(text).replace(' ', '_').replace('/', '_').replace('-', '_').lower()
    
    def create_user_profile(self, preferences):
        """Создание вектора предпочтений пользователя"""
        user_vector = np.zeros(len(self.feature_names))
        
        # Веса признаков
        weights = {
            'target': 2.0,      # Целевые мышцы
            'bodyPart': 1.5,    # Группы мышц
            'equipment': 1.0,   # Оборудование
            'difficulty': 1.2   # Сложность
        }
        
        # Обработка целевых мышц
        if 'target_muscles' in preferences and preferences['target_muscles']:
            for muscle in preferences['target_muscles']:
                feature_name = f"target_{self._normalize_name(muscle)}"
                if feature_name in self.feature_index:
                    idx = self.feature_index[feature_name]
                    user_vector[idx] = weights['target']
        
        # Обработка групп мышц
        if 'body_parts' in preferences and preferences['body_parts']:
            for part in preferences['body_parts']:
                feature_name = f"bodyPart_{self._normalize_name(part)}"
                if feature_name in self.feature_index:
                    idx = self.feature_index[feature_name]
                    user_vector[idx] = weights['bodyPart']
        
        # Обработка оборудования
        if 'equipment' in preferences and preferences['equipment']:
            for eq in preferences['equipment']:
                feature_name = f"equipment_{self._normalize_name(eq)}"
                if feature_name in self.feature_index:
                    idx = self.feature_index[feature_name]
                    user_vector[idx] = weights['equipment']
        
        # Обработка сложности
        if 'difficulty' in preferences and preferences['difficulty']:
            feature_name = f"difficulty_{preferences['difficulty']}"
            if feature_name in self.feature_index:
                idx = self.feature_index[feature_name]
                user_vector[idx] = weights['difficulty']
        
        # Нормализация вектора
        norm = np.linalg.norm(user_vector)
        if norm > 0:
            user_vector = user_vector / norm
        
        return user_vector
    
    def recommend(self, preferences, top_n=10):
        """Рекомендация упражнений"""
        try:
            # Создаем профиль пользователя
            user_profile = self.create_user_profile(preferences)
            
            # Вычисляем косинусное сходство
            similarities = cosine_similarity(
                user_profile.reshape(1, -1),
                self.feature_matrix
            )[0]
            
            # Получаем индексы топ-N упражнений
            top_indices = np.argsort(similarities)[-top_n:][::-1]
            
            # Формируем результат
            recommendations = []
            for idx in top_indices:
                exercise = {
                    'id': self.exercise_info['id'][idx],
                    'name': self.exercise_info['name'][idx],
                    'bodyPart': self.exercise_info['bodyPart'][idx],
                    'equipment': self.exercise_info['equipment'][idx],
                    'target': self.exercise_info['target'][idx],
                    'difficulty': self.exercise_info['difficulty'][idx] if 'difficulty' in self.exercise_info else 'intermediate',
                    'similarity': float(similarities[idx])
                }
                recommendations.append(exercise)
            
            return recommendations
            
        except Exception as e:
            print(f"❌ Ошибка в рекомендациях: {e}")
            return []
    
    def generate_workout(self, preferences, num_exercises=8):
        """Генерация сбалансированной тренировки"""
        try:
            # Получаем больше рекомендаций
            all_recs = self.recommend(preferences, top_n=num_exercises * 3)
            
            if not all_recs:
                return []
            
            # Обеспечиваем разнообразие по группам мышц
            selected = []
            used_groups = set()
            
            for exercise in all_recs:
                if len(selected) >= num_exercises:
                    break
                
                body_part = exercise['bodyPart']
                if body_part not in used_groups or len(used_groups) >= 3:
                    selected.append(exercise)
                    used_groups.add(body_part)
            
            # Если не хватило, добавляем самые похожие
            if len(selected) < num_exercises:
                for exercise in all_recs:
                    if len(selected) >= num_exercises:
                        break
                    if exercise not in selected:
                        selected.append(exercise)
            
            return selected
            
        except Exception as e:
            print(f"❌ Ошибка генерации тренировки: {e}")
            return []

def load_categories(categories_path='models/categories.json'):
    """Загрузка категорий для интерфейса"""
    try:
        if not os.path.exists(categories_path):
            print(f"⚠️ Файл категорий не найден: {categories_path}")
            return get_default_categories()
        
        with open(categories_path, 'r', encoding='utf-8') as f:
            categories = json.load(f)
        
        print(f"✅ Категории загружены")
        return categories
        
    except Exception as e:
        print(f"❌ Ошибка загрузки категорий: {e}")
        return get_default_categories()

def get_default_categories():
    """Категории по умолчанию"""
    return {
        'body_parts': ['waist', 'chest', 'back', 'upper legs', 'shoulders', 'upper arms'],
        'equipment': ['body weight', 'dumbbell', 'barbell', 'cable', 'machine', 'resistance band'],
        'targets': ['abs', 'pectorals', 'quads', 'lats', 'delts', 'biceps', 'triceps', 'glutes', 'hamstrings'],
        'difficulties': ['beginner', 'intermediate', 'advanced', 'expert']
    }