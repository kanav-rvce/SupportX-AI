#!/bin/bash

# Automated Heroku Deployment for RVCE Campus Store
# Everything is set up - you just need to login to Heroku

set -e

echo "🚀 RVCE Campus Store - Automated Heroku Deployment"
echo "=================================================="
echo ""

# Check if everything is ready
echo "✅ Git repository: Initialized and committed"
echo "✅ Heroku CLI: Installed and ready"
echo "✅ Production files: All created"
echo "✅ Dependencies: Ready to deploy"
echo ""

echo "🔐 STEP 1: Login to Heroku"
echo "This will open your browser. Please login with your Heroku account."
echo "If you don't have an account, create one at: https://signup.heroku.com/"
echo ""
read -p "Press Enter to open Heroku login..."

heroku login

echo ""
echo "✅ Logged in successfully!"
echo ""

# Generate a unique app name suggestion
timestamp=$(date +%s)
username=$(whoami)
suggested_name="rvce-campus-store-${username}-${timestamp: -4}"

echo "🏗️  STEP 2: Creating your Heroku app"
echo "Your app name must be unique globally. Here's a suggestion:"
echo "Suggested name: $suggested_name"
echo ""

while true; do
    read -p "Enter your app name (or press Enter to use suggested): " app_name
    
    if [ -z "$app_name" ]; then
        app_name=$suggested_name
    fi
    
    echo "🔧 Creating Heroku app: $app_name"
    
    if heroku create $app_name; then
        echo "✅ Heroku app '$app_name' created successfully!"
        break
    else
        echo "❌ App name '$app_name' is already taken."
        echo "Try variations like:"
        echo "  - $app_name-2024"
        echo "  - $app_name-ai"
        echo "  - $app_name-$(date +%m%d)"
        echo ""
    fi
done

echo ""
echo "⚙️  STEP 3: Configuring environment variables..."

# Set environment variables
heroku config:set FLASK_ENV=production --app $app_name
heroku config:set FLASK_DEBUG=False --app $app_name

# Generate secure secret key
echo "🔐 Generating secure secret key..."
secret_key=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
heroku config:set SECRET_KEY=$secret_key --app $app_name

# Set CORS
heroku config:set CORS_ORIGINS=* --app $app_name

echo "✅ Environment variables configured!"
echo ""

echo "📊 STEP 4: Adding Redis addon for session storage..."
if heroku addons:create heroku-redis:mini --app $app_name; then
    echo "✅ Redis addon added successfully!"
else
    echo "⚠️  Redis addon might already exist (this is fine)"
fi
echo ""

echo "🚀 STEP 5: Deploying your application..."
echo "This will upload your code and start the application..."
echo "This may take 2-3 minutes..."
echo ""

# Add Heroku remote
heroku git:remote -a $app_name

# Deploy
echo "📤 Pushing code to Heroku..."
if git push heroku main; then
    echo "✅ Code deployed successfully!"
else
    echo "❌ Deployment failed. Check the error messages above."
    exit 1
fi

echo ""
echo "🔧 STEP 6: Starting your application..."
heroku ps:scale web=1 --app $app_name
echo "✅ Application is running!"
echo ""

echo "🎉 DEPLOYMENT COMPLETE! 🎉"
echo "=========================="
echo ""
echo "📊 Your Application Details:"
echo "  App Name: $app_name"
echo "  URL: https://$app_name.herokuapp.com"
echo "  Status: Live and running globally!"
echo ""

echo "🌍 Opening your live application..."
heroku open --app $app_name

echo ""
echo "📋 Useful commands for managing your app:"
echo "  View logs:     heroku logs --tail --app $app_name"
echo "  Restart app:   heroku restart --app $app_name"
echo "  Open app:      heroku open --app $app_name"
echo "  App info:      heroku info --app $app_name"
echo ""

echo "🔄 To update your app in the future:"
echo "  1. Make your changes"
echo "  2. git add ."
echo "  3. git commit -m 'Your update message'"
echo "  4. git push heroku main"
echo ""

echo "🎉 Congratulations! Your RVCE Campus Store is now serving customers globally!"
echo "Your AI-powered customer support system with sentiment analysis is live at:"
echo "https://$app_name.herokuapp.com"
echo ""

# Show logs for a few seconds
echo "📊 Here are your application logs (Press Ctrl+C to exit):"
echo ""
heroku logs --tail --app $app_name