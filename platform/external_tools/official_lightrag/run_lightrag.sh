#!/bin/bash

# Configuration
VENV_DIR="venv_lightrag"
PORT=9621

echo "============================================"
echo "   Official LightRAG Server Launcher"
echo "============================================"

# 1. Create Virtual Environment if missing
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment ($VENV_DIR)..."
    python3 -m venv $VENV_DIR
    echo "Installing lightrag-hku[api] vector database extensions..."
    # Installing with common vector DB support (qdrant, neo4j)
    source $VENV_DIR/bin/activate
    pip install "lightrag-hku[api]"
else
    source $VENV_DIR/bin/activate
fi

# 2. Setup .env file
if [ ! -f ".env" ]; then
    echo "Creating .env configuration file..."
    cat <<EOF > .env
# --- LightRAG Configuration ---
# See official repo for more options

# Server
HOST=0.0.0.0
PORT=$PORT
WORKERS=2

# LLM Binding (Default: OpenAI)
# Change to 'ollama' if needed
LLM_BINDING=openai
LLM_MODEL=gpt-4o
LLM_BINDING_API_KEY=YOUR_OPENAI_KEY_HERE

# Embedding Binding (Default: Ollama for cost savings)
EMBEDDING_BINDING=ollama
EMBEDDING_MODEL=bge-m3:latest
EMBEDDING_BINDING_HOST=http://localhost:11434

# Storage (Default: Json/Memory)
WORKING_DIR=./rag_storage
INPUT_DIR=./inputs

# Recommendation: Create a Neo4j workspace if you want to use Neo4j
# NEO4J_URI=neo4j://localhost:7687
# NEO4J_USERNAME=neo4j
# NEO4J_PASSWORD=password
EOF
    echo "⚠️  Created .env file. PLEASE EDIT IT with your API Keys!"
fi

# 3. Create directories
mkdir -p inputs
mkdir -p rag_storage

# 4. Run Server
echo "Starting LightRAG Server at http://localhost:$PORT"
echo "Swagger UI: http://localhost:$PORT/docs"
echo "Press Ctrl+C to stop."
echo "--------------------------------------------"

lightrag-server --port $PORT
