// ПОРОЖДЁННЫЙ ФАЙЛ. Не править руками: изменение потеряется при
// следующем `npm run schemas`. Источник — docs/api/openapi.yaml.
// Порождено scripts/generate-schemas.js.
/* eslint-disable */
// prettier-ignore
const definitions = {
  "Problem": {
    "title": "Проблема (RFC 9457)",
    "description": "Единый формат любой ошибки API.",
    "type": "object",
    "required": [
      "type",
      "title",
      "status",
      "instance",
      "request_id"
    ],
    "properties": {
      "type": {
        "type": "string",
        "description": "Машиночитаемый адрес вида проблемы.",
        "examples": [
          "https://api.evenings.example/problems/evening-not-found"
        ]
      },
      "title": {
        "type": "string",
        "examples": [
          "Вечер не найден"
        ]
      },
      "status": {
        "type": "integer",
        "examples": [
          404
        ]
      },
      "detail": {
        "type": "string",
        "description": "Человекочитаемое пояснение; в ответе 500 отсутствует."
      },
      "instance": {
        "type": "string",
        "description": "Путь запроса, породившего ошибку."
      },
      "request_id": {
        "type": "string",
        "description": "Совпадает с заголовком X-Request-Id и записью в журнале."
      },
      "errors": {
        "type": "array",
        "description": "Поля, не прошедшие проверку (только 422).",
        "items": {
          "type": "object",
          "properties": {
            "field": {
              "type": "string"
            },
            "message": {
              "type": "string"
            }
          }
        }
      }
    }
  },
  "Credentials": {
    "type": "object",
    "required": [
      "email",
      "password"
    ],
    "properties": {
      "email": {
        "type": "string",
        "format": "email",
        "maxLength": 320,
        "pattern": "^[A-Za-z0-9._%+-]+@(?!-)[A-Za-z0-9-]+\\.[A-Za-z]{2,}$"
      },
      "password": {
        "type": "string",
        "minLength": 8,
        "maxLength": 128
      }
    }
  },
  "TokenPair": {
    "type": "object",
    "required": [
      "access_token",
      "refresh_token",
      "expires_in"
    ],
    "properties": {
      "access_token": {
        "type": "string",
        "description": "Маркер доступа, 15 минут."
      },
      "refresh_token": {
        "type": "string",
        "description": "Обновляющий маркер, 7 дней."
      },
      "expires_in": {
        "type": "integer",
        "description": "Срок маркера доступа в секундах (900).",
        "examples": [
          900
        ]
      }
    }
  },
  "RefreshRequest": {
    "type": "object",
    "required": [
      "refresh_token"
    ],
    "properties": {
      "refresh_token": {
        "type": "string",
        "minLength": 20
      }
    }
  },
  "Role": {
    "type": "string",
    "enum": [
      "visitor",
      "organizer"
    ],
    "description": "Роль из маркера доступа; повышение прав через тело запрещено."
  },
  "EveningSummary": {
    "type": "object",
    "required": [
      "id",
      "category",
      "title",
      "venue_name",
      "starts_at",
      "ends_at",
      "status",
      "price_leader_rub",
      "price_follower_rub"
    ],
    "properties": {
      "id": {
        "type": "string",
        "format": "uuid"
      },
      "category": {
        "type": "string"
      },
      "title": {
        "type": "string",
        "maxLength": 200
      },
      "venue_name": {
        "type": "string",
        "maxLength": 200
      },
      "starts_at": {
        "type": "string",
        "format": "date-time"
      },
      "ends_at": {
        "type": "string",
        "format": "date-time"
      },
      "status": {
        "type": "string"
      },
      "price_leader_rub": {
        "type": "integer",
        "minimum": 0
      },
      "price_follower_rub": {
        "type": "integer",
        "minimum": 0
      }
    }
  },
  "EveningsPage": {
    "type": "object",
    "description": "Страница афиши; именована по требованию потребителя (ЛР 8) — клиент проверяет ответ по имени схемы.",
    "required": [
      "items"
    ],
    "properties": {
      "items": {
        "type": "array",
        "items": {
          "$ref": "#/definitions/EveningSummary"
        }
      }
    }
  },
  "AttendanceCounts": {
    "type": "object",
    "required": [
      "leaders",
      "followers",
      "total"
    ],
    "properties": {
      "leaders": {
        "type": "integer",
        "minimum": 0
      },
      "followers": {
        "type": "integer",
        "minimum": 0
      },
      "total": {
        "type": "integer",
        "minimum": 0
      }
    }
  },
  "AttendanceResponse": {
    "type": "object",
    "required": [
      "counts"
    ],
    "properties": {
      "counts": {
        "$ref": "#/definitions/AttendanceCounts"
      },
      "participants": {
        "type": "array",
        "description": "Состав «Кто идёт»; ники — публичная информация вечера.",
        "items": {
          "type": "object",
          "required": [
            "nickname",
            "dance_role"
          ],
          "properties": {
            "nickname": {
              "type": "string"
            },
            "dance_role": {
              "type": [
                "string",
                "null"
              ],
              "enum": [
                "leader",
                "follower",
                null
              ]
            }
          }
        }
      }
    }
  },
  "CreateEveningRequest": {
    "type": "object",
    "required": [
      "category",
      "title",
      "venue_name",
      "starts_at",
      "ends_at",
      "capacity",
      "price_leader_rub",
      "price_follower_rub"
    ],
    "properties": {
      "category": {
        "type": "string",
        "enum": [
          "dance",
          "standup",
          "quiz",
          "concert",
          "games"
        ]
      },
      "title": {
        "type": "string",
        "minLength": 1,
        "maxLength": 200
      },
      "venue_name": {
        "type": "string",
        "minLength": 1,
        "maxLength": 200
      },
      "starts_at": {
        "type": "string",
        "format": "date-time"
      },
      "ends_at": {
        "type": "string",
        "format": "date-time"
      },
      "capacity": {
        "type": "integer",
        "minimum": 1,
        "maximum": 1000
      },
      "price_leader_rub": {
        "type": "integer",
        "minimum": 0
      },
      "price_follower_rub": {
        "type": "integer",
        "minimum": 0
      }
    }
  },
  "EveningFull": {
    "allOf": [
      {
        "$ref": "#/definitions/EveningSummary"
      },
      {
        "type": "object",
        "required": [
          "organizer_id",
          "capacity",
          "allowed_dance_roles"
        ],
        "properties": {
          "organizer_id": {
            "type": "string",
            "format": "uuid"
          },
          "capacity": {
            "type": "integer",
            "minimum": 1
          },
          "allowed_dance_roles": {
            "type": "array",
            "description": "Роли в паре, которые примет запись; пусто у нетанцевальных\nкатегорий. Добавлено по требованию потребителя (ЛР 8):\nклиент строит форму записи по этому полю. Обязательное: без\nнего форму не построить, а образы api и клиента выкладываются\nвместе.\n",
            "items": {
              "type": "string",
              "enum": [
                "leader",
                "follower"
              ]
            },
            "examples": [
              [
                "leader",
                "follower"
              ],
              []
            ],
            "maxItems": 2
          }
        }
      }
    ]
  },
  "RegistrationsPage": {
    "type": "object",
    "description": "«Мои записи»; именована по требованию потребителя (ЛР 8).",
    "required": [
      "items"
    ],
    "properties": {
      "items": {
        "type": "array",
        "items": {
          "$ref": "#/definitions/RegistrationResponse"
        }
      }
    }
  },
  "RegistrationResponse": {
    "type": "object",
    "required": [
      "id",
      "evening_id",
      "user_id",
      "dance_role",
      "status"
    ],
    "properties": {
      "id": {
        "type": "string",
        "format": "uuid"
      },
      "evening_id": {
        "type": "string",
        "format": "uuid"
      },
      "user_id": {
        "type": "string",
        "format": "uuid"
      },
      "dance_role": {
        "type": [
          "string",
          "null"
        ],
        "enum": [
          "leader",
          "follower",
          null
        ],
        "description": "Роль в паре; null для нетанцевальных категорий."
      },
      "status": {
        "type": "string"
      },
      "evening_title": {
        "type": "string",
        "maxLength": 200,
        "description": "Название вечера — добавлено по требованию потребителя (ЛР 8):\nподтверждение и список показывают его без второго запроса.\n"
      },
      "evening_starts_at": {
        "type": "string",
        "format": "date-time",
        "description": "Начало вечера — добавлено по требованию потребителя (ЛР 8)."
      }
    }
  },
  "CreateRegistrationRequest": {
    "type": "object",
    "required": [
      "dance_role"
    ],
    "properties": {
      "dance_role": {
        "type": [
          "string",
          "null"
        ],
        "enum": [
          "leader",
          "follower",
          null
        ],
        "description": "Роль в паре; null для нетанцевальных категорий."
      }
    }
  },
  "CancellationRequest": {
    "type": "object",
    "description": "Причина обязательна для организатора (снятие записи), посетителю не нужна.",
    "properties": {
      "reason": {
        "type": "string",
        "minLength": 1,
        "maxLength": 500
      }
    }
  }
};

// По имени схемы (schemas.EveningsPage) и все определения для ссылок $ref
export const schemas = { definitions, ...definitions };
