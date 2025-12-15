# app/streamlit_app.py - БЕЗ РАЗДЕЛА УПРАВЛЕНИЯ БАЗОЙ ДАННЫХ
import streamlit as st
import pandas as pd
import numpy as np
import json
import sys
import os
import time
import uuid
from datetime import datetime

# Добавляем путь для импортов
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from model import FitnessRecommender, load_categories
from utils import format_recommendations
from fitness_metrics import metrics
from mongo_client import db_client

# Настройка страницы
st.set_page_config(
    page_title="🏋️ AI Fitness Generator",
    page_icon="🏋️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Запускаем сервер метрик
metrics.start_metrics_server()

# Инициализация сессии
if 'user_id' not in st.session_state:
    st.session_state.user_id = str(uuid.uuid4())[:8]
    metrics.track_user_activity(st.session_state.user_id)

if 'workout_history' not in st.session_state:
    st.session_state.workout_history = []

# Заголовок
st.title("🏋️ AI Генератор тренировок")
st.markdown("### Создавайте и сохраняйте персонализированные тренировки")

# Загрузка модели
@st.cache_resource
def load_model():
    start_time = time.time()
    try:
        model = FitnessRecommender('models/fitness_model_production.joblib')
        load_time = time.time() - start_time
        metrics.track_model_load(load_time)
        return model
    except Exception as e:
        st.error(f"❌ Ошибка загрузки модели: {e}")
        return None

@st.cache_resource
def load_app_categories():
    try:
        return load_categories('models/categories.json')
    except:
        return get_default_categories()

def get_default_categories():
    return {
        'body_parts': ['waist', 'chest', 'back', 'upper legs', 'shoulders', 'upper arms'],
        'equipment': ['body weight', 'dumbbell', 'barbell', 'cable', 'machine', 'resistance band'],
        'targets': ['abs', 'pectorals', 'quads', 'lats', 'delts', 'biceps', 'triceps', 'glutes', 'hamstrings'],
        'difficulties': ['beginner', 'intermediate', 'advanced', 'expert']
    }

# Загрузка данных
model = load_model()
if model is None:
    st.stop()

categories = load_app_categories()

# Сайдбар
with st.sidebar:
    st.header("⚙️ Настройки тренировки")
    
    selected_targets = st.multiselect(
        "🎯 Целевые мышцы",
        options=categories['targets'],
        default=['abs', 'pectorals']
    )
    
    selected_equipment = st.multiselect(
        "🏋️ Оборудование",
        options=categories['equipment'],
        default=['body weight', 'dumbbell']
    )
    
    difficulty = st.select_slider(
        "📊 Уровень сложности",
        options=categories['difficulties'],
        value='intermediate'
    )
    
    selected_body_parts = st.multiselect(
        "💪 Группы мышц",
        options=categories['body_parts'],
        default=['waist', 'chest']
    )
    
    num_exercises = st.slider(
        "🔢 Количество упражнений",
        min_value=4,
        max_value=15,
        value=8,
        step=1
    )
    
    # Настройки сохранения
    st.markdown("---")
    st.subheader("💾 Сохранение")
    
    save_to_db = st.checkbox("Сохранять в базу данных", value=True)
    include_preferences = st.checkbox("Сохранять настройки", value=True)
    
    # Статус подключения к БД
    if db_client.is_connected():
        st.success("✅ База данных подключена")
        try:
            stats = db_client.get_workout_stats()
            st.metric("Тренировок сохранено", stats.get('total_workouts', 0))
        except:
            pass
    else:
        st.warning("⚠️ База данных не подключена")
    
    # Кнопка генерации
    st.markdown("---")
    generate_btn = st.button(
        "🎯 Сгенерировать тренировку",
        type="primary",
        use_container_width=True,
        disabled=not (selected_targets and selected_equipment)
    )

# Главная область
if generate_btn and selected_targets and selected_equipment:
    # Создаем предпочтения
    preferences = {
        'target_muscles': selected_targets,
        'equipment': selected_equipment,
        'difficulty': difficulty,
        'body_parts': selected_body_parts if selected_body_parts else []
    }
    
    # Генерация тренировки
    generation_start = time.time()
    
    with st.spinner("🤖 AI подбирает упражнения..."):
        try:
            workout = model.generate_workout(preferences, num_exercises)
            generation_duration = time.time() - generation_start
            
            if workout:
                avg_similarity = np.mean([ex.get('similarity', 0) for ex in workout])
                metrics.track_recommendation(
                    status='success',
                    difficulty=difficulty,
                    duration=generation_duration,
                    similarity=avg_similarity
                )
                metrics.track_workout_generation(num_exercises, avg_similarity)
                
                # Сохранение в MongoDB
                if save_to_db and db_client.is_connected():
                    try:
                        save_prefs = preferences if include_preferences else None
                        workout_id = db_client.save_workout(
                            workout_data=workout,
                            preferences=save_prefs,
                            user_id=st.session_state.user_id
                        )
                        
                        if workout_id:
                            st.success(f"✅ Тренировка сохранена")
                            # Добавляем в историю сессии
                            st.session_state.workout_history.append({
                                'id': workout_id[:8],
                                'timestamp': datetime.now().strftime("%H:%M:%S"),
                                'exercises_count': len(workout)
                            })
                        else:
                            st.warning("⚠️ Не удалось сохранить тренировку в базу")
                    except Exception as e:
                        st.error(f"❌ Ошибка сохранения: {e}")
                elif save_to_db and not db_client.is_connected():
                    st.warning("⚠️ База данных не подключена, тренировка не сохранена")
                else:
                    st.info("ℹ️ Тренировка не сохранена (опция отключена)")
                
            else:
                metrics.track_recommendation(status='failed', difficulty=difficulty)
                st.warning("⚠️ Не удалось сгенерировать тренировку")
                st.stop()
                
        except Exception as e:
            metrics.track_recommendation(status='error', difficulty=difficulty)
            st.error(f"❌ Ошибка генерации: {e}")
            st.stop()
    
    # Отображение результатов
    st.header("🎉 Ваша тренировка")
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Упражнений", len(workout))
    with col2:
        unique_parts = len(set([ex.get('bodyPart', '') for ex in workout]))
        st.metric("Групп мышц", unique_parts)
    with col3:
        avg_sim = np.mean([ex.get('similarity', 0) for ex in workout])
        st.metric("Релевантность", f"{avg_sim:.1%}")
    with col4:
        st.metric("Время генерации", f"{generation_duration:.2f}s")
    
    # Таблица упражнений
    st.subheader("📋 План тренировки")
    workout_df = pd.DataFrame(workout)
    
    if not workout_df.empty:
        workout_df['similarity_percent'] = workout_df['similarity'].apply(lambda x: f"{x:.1%}")
        workout_df['№'] = range(1, len(workout_df) + 1)
        workout_df = workout_df[['№', 'name', 'bodyPart', 'target', 'equipment', 'similarity_percent']]
        workout_df.columns = ['№', 'Упражнение', 'Группа', 'Цель', 'Оборудование', 'Релевантность']
        
        st.dataframe(workout_df, use_container_width=True, hide_index=True)
        
        # Детали упражнений
        st.subheader("📝 Детали упражнений")
        for i, ex in enumerate(workout, 1):
            with st.expander(f"{i}. {ex['name']} ({ex.get('similarity', 0):.1%})"):
                col_a, col_b = st.columns(2)
                with col_a:
                    st.write(f"**Группа мышц:** {ex.get('bodyPart', 'N/A')}")
                    st.write(f"**Целевая мышца:** {ex.get('target', 'N/A')}")
                    st.write(f"**Оборудование:** {ex.get('equipment', 'N/A')}")
                with col_b:
                    similarity = ex.get('similarity', 0)
                    st.progress(similarity)
                    if similarity > 0.7:
                        st.success("Отлично подходит!")
                    elif similarity > 0.4:
                        st.info("Хорошее соответствие")
                    else:
                        st.warning("Удовлетворительно")
    
    # Экспорт
    st.subheader("📤 Экспорт тренировки")
    exp_col1, exp_col2 = st.columns(2)
    
    with exp_col1:
        workout_json = json.dumps(workout, ensure_ascii=False, indent=2)
        if st.download_button(
            "💾 Скачать JSON",
            workout_json,
            f"workout_{datetime.now().strftime('%Y%m%d_%H%M')}.json",
            "application/json",
            use_container_width=True
        ):
            metrics.track_export('json')
            st.success("✅ JSON файл готов к скачиванию")
    
    with exp_col2:
        csv = pd.DataFrame(workout).to_csv(index=False)
        if st.download_button(
            "📊 Скачать CSV",
            csv,
            f"workout_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
            "text/csv",
            use_container_width=True
        ):
            metrics.track_export('csv')
            st.success("✅ CSV файл готов к скачиванию")

# История сессии
if st.session_state.workout_history:
    with st.sidebar:
        st.markdown("---")
        st.subheader("📜 История сессии")
        for i, hist in enumerate(st.session_state.workout_history[-5:], 1):
            st.caption(f"{i}. {hist['timestamp']} - {hist['exercises_count']} упр.")
