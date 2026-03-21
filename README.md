# 🎬 Cinema Microservices System

A production-ready cinema booking platform demonstrating modern microservices architecture with event-driven design, API gateway pattern, caching strategies, Stripe checkout payments, and JWT-based RBAC.

**Tech Stack**: FastAPI • Docker • Nginx • Redis • RabbitMQ • SQLAlchemy • Stripe • JWT

---

## 📐 System Architecture

```mermaid
graph TB
    Client["🖥️ Frontend<br/>Vanilla JS"]
    Gateway["⚙️ Nginx API Gateway<br/>Port 8080"]
    
    AuthSvc["🔐 Auth Service<br/>FastAPI"]
    MovieSvc["🎥 Movie Service<br/>+ Redis"]
    BookingSvc["🎫 Booking Service"]
    Stripe["💳 Stripe Checkout"]
    
    Redis["💾 Redis"]
    RabbitMQ["📨 RabbitMQ"]
    NotifSvc["🔔 Notification Worker"]
    
    Client -->|HTTP| Gateway
    Gateway -->|/auth/*| AuthSvc
    Gateway -->|/movies/*| MovieSvc
    Gateway -->|/bookings/*| BookingSvc
    BookingSvc -->|Create session| Stripe
    Stripe -->|Success callback| BookingSvc
    MovieSvc -->|Cache| Redis
    BookingSvc -->|Events| RabbitMQ
    RabbitMQ -->|Consume| NotifSvc
```

### Architecture Patterns
- **API Gateway**: Nginx routing, reverse proxy, CORS handling
- **Event-Driven**: RabbitMQ async messaging between services
- **Cache-Aside**: Redis for movie catalog (TTL-based invalidation)
- **RBAC**: JWT tokens with role claims (admin/user)
- **Microservices**: Autonomous services with isolated databases

---

## 🛠️ Tech Stack

**Backend**: FastAPI • Uvicorn • SQLAlchemy • Pydantic  
**Auth**: PyJWT (HS256) • bcrypt + passlib  
**Payments**: Stripe Checkout  
**Cache**: Redis (Cache-Aside pattern)  
**Message Queue**: RabbitMQ (pika)  
**API Gateway**: Nginx  
**DevOps**: Docker • Docker Compose • python-dotenv  
**Frontend**: Vanilla JS • Tailwind CSS

---

## 🚀 Quick Start

### Prerequisites
- Docker Desktop
- Git

### Setup & Run

```bash
git clone https://github.com/your-org/cinema-microservices.git
cd cinema-microservices

# Configure environment
cp .env.example .env

# Start all services
docker-compose up -d --build
```

Wait ~10s for services to initialize. Verify:
```bash
docker-compose ps
```

### Access Points

| Service | URL |
|---------|-----|
| **Ngnix API Gateway** | http://localhost:8080 |
| **Movie API Docs** | http://localhost:8080/api/movies/docs |
| **Booking API Docs** | http://localhost:8080/api/bookings/docs |
| **Auth API Docs** | http://localhost:8080/api/auth/docs |
| **RabbitMQ UI** | http://localhost:15672 (guest/guest) |
| **Redis CLI** | `docker-compose exec redis redis-cli` |

---

## 🔐 Authentication

JWT tokens with claims:
```json
{
  "sub": "username",
  "role": "admin|user",
  "exp": 1234567890
}
```

**Authorization**: Admins can create/delete movies and buy tickets. Users can only buy tickets.

---

## 📁 Project Structure

```
cinema-microservices/
├── api_gateway/
├── auth_service/
├── booking_service/
├── movie_service/
├── notification_service/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── index.html
├── README.md
└── requirements.txt
```

---

## ⚙️ Configuration
### Environment Variables (.env)
```env
SECRET_KEY=change_this_in_production
DATABASE_URL=sqlite:///./cinema.db
API_GATEWAY_URL=http://localhost:8080
STRIPE_SECRET_KEY=sk_test_your_key_here
```

---

**Last Updated**: March 2026 | **Version**: 1.0.0
