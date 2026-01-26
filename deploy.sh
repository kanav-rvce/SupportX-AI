#!/bin/bash

# RVCE Campus Store Deployment Script
# This script helps deploy your application to various platforms

set -e

echo "🚀 RVCE Campus Store Deployment Helper"
echo "======================================"

# Function to deploy to Heroku
deploy_heroku() {
    echo "📦 Deploying to Heroku..."
    
    # Check if Heroku CLI is installed
    if ! command -v heroku &> /dev/null; then
        echo "❌ Heroku CLI not found. Please install it first:"
        echo "   https://devcenter.heroku.com/articles/heroku-cli"
        exit 1
    fi
    
    # Login to Heroku
    echo "🔐 Please login to Heroku..."
    heroku login
    
    # Create app if it doesn't exist
    read -p "Enter your Heroku app name: " app_name
    
    if heroku apps:info $app_name &> /dev/null; then
        echo "✅ App $app_name already exists"
    else
        echo "🆕 Creating new Heroku app: $app_name"
        heroku create $app_name
    fi
    
    # Set environment variables
    echo "⚙️ Setting environment variables..."
    heroku config:set FLASK_ENV=production --app $app_name
    heroku config:set FLASK_DEBUG=False --app $app_name
    
    # Generate secret key
    secret_key=$(python -c 'import secrets; print(secrets.token_hex(32))')
    heroku config:set SECRET_KEY=$secret_key --app $app_name
    
    # Add Redis addon
    echo "📊 Adding Redis addon..."
    heroku addons:create heroku-redis:mini --app $app_name || echo "Redis addon already exists"
    
    # Deploy
    echo "🚀 Deploying to Heroku..."
    git add .
    git commit -m "Deploy to Heroku" || echo "No changes to commit"
    heroku git:remote -a $app_name
    git push heroku main
    
    echo "✅ Deployment complete!"
    echo "🌐 Your app is available at: https://$app_name.herokuapp.com"
}

# Function to deploy to Railway
deploy_railway() {
    echo "🚂 Deploying to Railway..."
    
    if ! command -v railway &> /dev/null; then
        echo "❌ Railway CLI not found. Please install it first:"
        echo "   npm install -g @railway/cli"
        exit 1
    fi
    
    echo "🔐 Please login to Railway..."
    railway login
    
    echo "🆕 Creating new Railway project..."
    railway init
    
    echo "⚙️ Setting environment variables..."
    railway variables set FLASK_ENV=production
    railway variables set FLASK_DEBUG=False
    
    # Generate secret key
    secret_key=$(python -c 'import secrets; print(secrets.token_hex(32))')
    railway variables set SECRET_KEY=$secret_key
    
    echo "🚀 Deploying to Railway..."
    railway up
    
    echo "✅ Deployment complete!"
    echo "🌐 Check your Railway dashboard for the app URL"
}

# Function to deploy with Docker
deploy_docker() {
    echo "🐳 Setting up Docker deployment..."
    
    if ! command -v docker &> /dev/null; then
        echo "❌ Docker not found. Please install Docker first:"
        echo "   https://docs.docker.com/get-docker/"
        exit 1
    fi
    
    echo "🔧 Building Docker image..."
    docker build -t rvce-campus-store .
    
    echo "🚀 Starting with Docker Compose..."
    docker-compose up -d
    
    echo "✅ Deployment complete!"
    echo "🌐 Your app is available at: http://localhost:5002"
    echo "📊 Redis is available at: localhost:6379"
}

# Function to deploy to DigitalOcean
deploy_digitalocean() {
    echo "🌊 DigitalOcean App Platform deployment..."
    echo "📋 Please follow these steps:"
    echo ""
    echo "1. Go to https://cloud.digitalocean.com/apps"
    echo "2. Click 'Create App'"
    echo "3. Connect your GitHub repository"
    echo "4. Select this repository and branch"
    echo "5. DigitalOcean will auto-detect the Python app"
    echo "6. Set these environment variables:"
    echo "   - FLASK_ENV=production"
    echo "   - FLASK_DEBUG=False"
    echo "   - SECRET_KEY=<generate-a-secret-key>"
    echo "7. Deploy!"
    echo ""
    echo "💡 Your app.json file contains the configuration"
}

# Function to setup local production
setup_local_production() {
    echo "🏠 Setting up local production environment..."
    
    # Install production requirements
    echo "📦 Installing production requirements..."
    pip install -r requirements_production.txt
    
    # Copy environment file
    if [ ! -f .env ]; then
        echo "📝 Creating .env file..."
        cp .env.production .env
        echo "⚠️  Please edit .env file with your production values"
    fi
    
    # Create logs directory
    mkdir -p logs
    
    echo "✅ Local production setup complete!"
    echo "🚀 Run with: gunicorn --config gunicorn.conf.py app_production:app"
}

# Main menu
echo ""
echo "Choose deployment option:"
echo "1) Heroku (Free tier available)"
echo "2) Railway (Free tier available)"
echo "3) Docker (Local/VPS)"
echo "4) DigitalOcean App Platform"
echo "5) Setup local production"
echo "6) Exit"
echo ""

read -p "Enter your choice (1-6): " choice

case $choice in
    1)
        deploy_heroku
        ;;
    2)
        deploy_railway
        ;;
    3)
        deploy_docker
        ;;
    4)
        deploy_digitalocean
        ;;
    5)
        setup_local_production
        ;;
    6)
        echo "👋 Goodbye!"
        exit 0
        ;;
    *)
        echo "❌ Invalid choice. Please run the script again."
        exit 1
        ;;
esac