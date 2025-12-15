// mongodb/init-mongo.js
// Скрипт инициализации MongoDB при первом запуске

print("🚀 Инициализация MongoDB для Fitness App...");

// Создаем базу данных
db = db.getSiblingDB('fitness_app');

// Создаем коллекцию workouts
db.createCollection('workouts', {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["created_at", "exercises"],
      properties: {
        created_at: {
          bsonType: "date",
          description: "Дата создания тренировки"
        },
        exercises: {
          bsonType: "array",
          description: "Список упражнений",
          minItems: 1,
          items: {
            bsonType: "object",
            required: ["name", "bodyPart", "target"],
            properties: {
              name: { bsonType: "string" },
              bodyPart: { bsonType: "string" },
              target: { bsonType: "string" },
              equipment: { bsonType: "string" },
              difficulty: { bsonType: "string" },
              similarity: { bsonType: "double" }
            }
          }
        },
        preferences: {
          bsonType: "object",
          description: "Предпочтения пользователя"
        },
        user_id: {
          bsonType: "string",
          description: "Идентификатор пользователя"
        },
        stats: {
          bsonType: "object",
          description: "Статистика тренировки"
        }
      }
    }
  }
});

// Создаем индексы для оптимизации
db.workouts.createIndex({ "created_at": -1 });
db.workouts.createIndex({ "target_muscles": 1 });
db.workouts.createIndex({ "equipment": 1 });
db.workouts.createIndex({ "difficulty": 1 });
db.workouts.createIndex({ "user_id": 1 });

// Создаем коллекцию для статистики
db.createCollection('app_stats', {
  capped: true,
  size: 1048576, // 1MB
  max: 1000
});

// Вставляем начальную статистику
db.app_stats.insertOne({
  type: "initialization",
  timestamp: new Date(),
  message: "База данных Fitness App инициализирована",
  version: "1.0.0"
});

print("✅ MongoDB инициализирована для Fitness App");
print("   База данных: fitness_app");
print("   Коллекции: workouts, app_stats");
print("   Индексы созданы");