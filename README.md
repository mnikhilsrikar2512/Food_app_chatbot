# FoodApp - Restaurant Chatbot API

A modern, intelligent chatbot API built with FastAPI that provides real-time assistance for restaurant inquiries, menu browsing, and customer support. This application is designed for seamless integration with web and mobile frontends.

---

## 🌟 Features

- **Intelligent Chatbot**: AI-powered conversational interface using natural language processing
- **Web Scraping**: Automatically fetches and caches restaurant information from web pages
- **Fuzzy Matching**: Smart intent recognition with fuzzy string matching for better user understanding
- **Real-time Processing**: Instant responses to customer inquiries
- **CORS Enabled**: Ready for frontend integration with any domain
- **Health Check Endpoint**: Built-in monitoring and reliability checks
- **Multi-Intent Support**: Handles location, menu, contact, hours, and general inquiries

---

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- pip (Python package manager)

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd Foodapp
   ```

2. **Create a virtual environment**
   ```bash
   python3 -m venv Food_venv
   source Food_venv/bin/activate  # On Windows: Food_venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

### Running the Application

Start the FastAPI server:

```bash
uvicorn main:app --reload
```

The server will be available at `http://localhost:8000`

---

## 📋 API Endpoints

### Chat Endpoint
**POST** `/chat`

Send a user message and receive an intelligent response.

**Request:**
```json
{
  "message": "What's on your menu?"
}
```

**Response:**
```json
{
  "reply": "Our menu includes Binary Burger, Code Pasta, and more! What would you like to know?"
}
```

### Health Check
**GET** `/health`

Check the status of the API.

**Response:**
```json
{
  "status": "ok"
}
```

---

## 🏗️ Project Structure

```
Foodapp/
├── main.py                 # FastAPI application and routes
├── chatbot_logic.py        # Core chatbot logic and intent processing
├── models.py              # Pydantic data models
├── restaurant_info.txt    # Restaurant information database
├── Food_venv/             # Python virtual environment
├── requirements.txt       # Project dependencies
└── README.md             # This file
```

---

## 🔧 Configuration

### Restaurant

Run one copy for each restaurant, with its own name and website:

```bash
RESTAURANT_NAME="Spice Hub" RESTAURANT_SITE="https://spicehub.example" uvicorn main:app
```

Both default to FoodNyle. The website needs the pages `/About`, `/Menu` and `/Contact`.

### Access Keys

Set `API_KEYS` to give each customer their own key. Requests must then send it in the `X-API-Key` header, and removing a key ends that customer's access after a restart. Without `API_KEYS` the API is open, so only run it that way on your own computer.

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"   # makes a key
API_KEYS="acme:KEY1,beta:KEY2" uvicorn main:app
```

Call `/chat` from the restaurant's own server. A key placed in a web page can be read by any visitor.

### Web Pages for Scraping

By default, the chatbot scrapes information from the following pages:

- **Home**: https://netapp.foodnyle.com/
- **About**: https://netapp.foodnyle.com/About
- **Menu**: https://netapp.foodnyle.com/Menu
- **Contact**: https://netapp.foodnyle.com/Contact

Cache TTL: 1 hour (3600 seconds)

### Intent Categories

The chatbot recognizes the following intents:

- **Location**: Where are you, address, located, outlet, branch
- **Menu**: Menu, food, dishes, eat, serve, items
- **About**: About, who are you, story, history
- **Contact**: Contact, phone, email, reach, call
- **Hours**: Open, close, timing, when

It also understands price limits, such as "veg starters under 200" or "biryani above 150 and below 300".

---

## 📦 Dependencies

- **fastapi** - Modern web framework for building APIs
- **uvicorn** - ASGI server for running FastAPI
- **pydantic** - Data validation using Python type annotations
- **requests** - HTTP library for web scraping
- **beautifulsoup4** - HTML/XML parsing library
- **thefuzz** - Fuzzy string matching for intent recognition

---

## 🛠️ Development

### Project Setup

```bash
# Create virtual environment
python3 -m venv Food_venv

# Activate virtual environment
source Food_venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start development server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Automated Tests

```bash
pip install pytest httpx
python -m pytest
```

### Testing the API

Use curl, Postman, or any HTTP client:

```bash
# Test chat endpoint
curl -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello"}'

# Test health endpoint
curl "http://localhost:8000/health"
```

---

## 🔐 Security Notes

⚠️ **Current Configuration**: CORS is set to allow all origins (`"*"`)

For production deployment:

1. Restrict CORS to specific domains:
   ```python
   allow_origins=["https://yourdomain.com"]
   ```

2. Set `API_KEYS` (see Access Keys) and add rate limiting
3. Implement HTTPS
4. Use environment variables for sensitive data
5. Add input validation and sanitization

---

## 📝 Restaurant Information

**Restaurant**: The .NET Bistro

- **Founded**: 2024
- **Location**: 123 Code Lane, Silicon Valley
- **Special Features**:
  - Binary Burger (wagyu beef & brisket blend)
  - Gluten-free pasta options
  - 100% vegan cheese
  - Pick-up policy: 20 minutes from completion

---

## 🐛 Troubleshooting

### Port Already in Use
```bash
# Use a different port
uvicorn main:app --port 8001
```

### Module Not Found Errors
```bash
# Ensure virtual environment is activated
source Food_venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

### Web Scraping Issues
- Check internet connectivity
- Verify URLs are accessible
- Check cache TTL settings in `chatbot_logic.py`

---

## 📈 Future Enhancements

- [ ] Database integration for persistent chat history
- [ ] User authentication and profiles
- [ ] Advanced NLP using transformers
- [ ] Order management system
- [ ] Payment gateway integration
- [ ] Analytics and reporting dashboard
- [ ] Multi-language support
- [ ] Voice interface integration

---

## 📄 License

This project is licensed under the MIT License - see LICENSE file for details.

---

## 👥 Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📧 Support

For issues, questions, or suggestions, please open an issue on the repository or contact the development team.

---

**Last Updated**: February 2026  
**Version**: 1.0.0
