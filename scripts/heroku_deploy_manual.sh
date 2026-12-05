#!/bin/bash

# Complete Heroku Deployment Script for RVCE Campus Store
# This script walks you through the entire process step by step

set -e

echo "🚀 RVCE Campus Store - Complete Heroku Deployment Guide"
echo "======================================================="
echo ""

# Step 1: Check prerequisites
echo "📋 Step 1: Checking prerequisites..."

# Check if git is installed
if ! command -v git &> /dev/null; then
    echo "❌ Git is not installed. Please install Git first:"
    echo "   https://git-scm.com/downloads"
    exit 1
fi
echo "✅ Git is installed"

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3.11+"
    exit 1
fi
echo "✅ Python is installed"

# Check if Heroku CLI is installed
if ! command -v heroku &> /dev/null; then
    echo "❌ Heroku CLI is not installed."
    echo ""
    echo "📥 Installing Heroku CLI..."
    echo "Please run this command first:"
    echo "   brew tap heroku/brew && brew install heroku"
    echo ""
    echo "Or download from: https://devcenter.heroku.com/articles/heroku-cli"
    echo ""
    read -p "Press Enter after installing Heroku CLI..."
    
    # Check again
    if ! command -v heroku &> /dev/null; then
        echo "❌ Heroku CLI still not found. Please install it and try again."
        exit 1
    fi
fi
echo "✅ Heroku CLI is installed"

echo ""
echo "🎉 All prerequisites are met!"
echo ""

# Step 2: Heroku login
echo "📋 Step 2: Login to Heroku..."
echo "This will open your browser. Please login to your Heroku account."
echo ""
read -p "Press Enter to continue..."

heroku login

echo "✅ Logged in to Heroku successfully!"
echo ""

# Step 3: Initialize Git repository
echo "📋 Step 3: Preparing Git repository..."

if [ ! -d ".git" ]; then
    echo "🔧 Initializing Git repository..."
    git init
    git add .
    git commit -m "Initial commit - RVCE Campus Store for Heroku deployment"
    echo "✅ Git repository initialized"
else
    echo "✅ Git repository already exists"
    
    # Check if there are uncommitted changes
    if ! git diff-index --quiet HEAD --; then
        echo "🔧 Committing latest changes..."
        git add .
        git commit -m "Prepare for Heroku deployment - $(date)"
    fi
fi
echo ""

# Step 4: Create Heroku app
echo "📋 Step 4: Creating Heroku app..."
echo ""
echo "Your app name must be unique across all of Heroku."
echo "Good examples:"
echo "  - rvce-campus-store-2024"
echo "  - supportx-ai-rvce"
echo "  - my-campus-store-ai"
echo "  - rvce-store-$(whoami)"
echo ""

while true; do
    read -p "Enter your desired app name: " app_name
    
    if [ -z "$app_name" ]; then
        echo "❌ App name cannot be empty. Please try again."
        continue
    fi
    
    echo "🔧 Creating Heroku app: $app_name"
    
    if heroku create $app_name; then
        echo "✅ Heroku app '$app_name' created successfully!"
        break
    else
        echo "❌ App name '$app_name' is already taken or invalid."
        echo "Please try a different name."
        echo ""
    fi
done
echo ""

# Step 5: Configure environment variables
echo "📋 Step 5: Configuring environment variables..."

echo "🔧 Setting Flask environment..."
heroku config:set FLASK_ENV=production --app $app_name
heroku config:set FLASK_DEBUG=False --app $app_name

echo "🔧 Generating secure secret key..."
secret_key=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
heroku config:set SECRET_KEY=$secret_key --app $app_name

echo "🔧 Setting CORS configuration..."
heroku config:set CORS_ORIGINS=* --app $app_name

echo "✅ Environment variables configured!"
echo ""

# Step 6: Add Redis addon
echo "📋 Step 6: Adding Redis addon for session storage..."

if heroku addons:create heroku-redis:mini --app $app_name; then
    echo "✅ Redis addon added successfully!"
else
    echo "⚠️  Redis addon might already exist or failed to add."
    echo "This is usually not a problem for basic functionality."
fi
echo ""

# Step 7: Deploy application
echo "📋 Step 7: Deploying your application..."
echo ""
echo "🚀 This will upload your code to Heroku and start the application..."
echo "This process may take 2-3 minutes."
echo ""
read -p "Press Enter to start deployment..."

echo "🔧 Adding Heroku remote..."
heroku git:remote -a $app_name

echo "🔧 Pushing code to Heroku..."
if git push heroku main; then
    echo "✅ Code deployed successfully!"
else
    echo "⚠️  Deployment from 'main' branch failed. Trying current branch..."
    current_branch=$(git branch --show-current)
    if git push heroku $current_branch:main; then
        echo "✅ Code deployed successfully from $current_branch branch!"
    else
        echo "❌ Deployment failed. Please check the error messages above."
        exit 1
    fi
fi
echo ""

# Step 8: Scale application
echo "📋 Step 8: Starting your application..."

echo "🔧 Ensuring web dyno is running..."
heroku ps:scale web=1 --app $app_name

echo "✅ Application is now running!"
echo ""

# Step 9: Show application info
echo "📋 Step 9: Your application is live!"
echo ""
echo "🎉 DEPLOYMENT SUCCESSFUL! 🎉"
echo ""
echo "📊 Application Details:"
echo "  App Name: $app_name"
echo "  URL: https://$app_name.herokuapp.com"
echo "  Git Remote: heroku"
echo ""

# Step 10: Open application
echo "📋 Step 10: Opening your live application..."
echo ""
read -p "Press Enter to open your app in the browser..."

heroku open --app $app_name

echo ""
echo "🌍 Your RVCE Campus Store is now LIVE and accessible globally!"
echo ""
echo "📋 Useful commands for managing your app:"
echo "  View logs:     heroku logs --tail --app $app_name"
echo "  Restart app:   heroku restart --app $app_name"
echo "  Open app:      heroku open --app $app_name"
echo "  App info:      heroku info --app $app_name"
echo ""
echo "🔧 To update your app in the future:"
echo "  1. Make your changes"
echo "  2. git add ."
echo "  3. git commit -m 'Your update message'"
echo "  4. git push heroku main"
echo ""
echo "🎉 Congratulations! Your AI customer support system is serving customers worldwide!"
echo ""

# Optional: Show app logs
read -p "Would you like to see the application logs? (y/n): " show_logs
if [[ $show_logs =~ ^[Yy]$ ]]; then
    echo ""
    echo "📊 Application logs (Press Ctrl+C to exit):"
    heroku logs --tail --app $app_name
fi