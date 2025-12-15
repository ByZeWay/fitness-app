import pandas as pd
import json

def format_recommendations(recommendations):
    """Форматирование рекомендаций для отображения"""
    if not recommendations:
        return pd.DataFrame()
    
    df = pd.DataFrame(recommendations)
    df['similarity_percent'] = df['similarity'].apply(lambda x: f"{x:.1%}")
    return df

def export_to_json(recommendations, filename='workout.json'):
    """Экспорт в JSON"""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(recommendations, f, ensure_ascii=False, indent=2)

def export_to_csv(recommendations, filename='workout.csv'):
    """Экспорт в CSV"""
    df = pd.DataFrame(recommendations)
    df.to_csv(filename, index=False, encoding='utf-8-sig')