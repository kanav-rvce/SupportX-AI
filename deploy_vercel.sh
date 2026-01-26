#!/bin/bash

# Automated Vercel Deployment for RVCE Campus Store
# Optimized for serverless deployment with global CDN

set -e

echo "🚀 RVCE Campus Store - Vercel Deployment"
echo "========================================"
echo ""

# Check prerequisites
echo "📋 Checking prerequisites..."

if ! command -v vercel &> /dev/null; then
    echo "❌ Vercel CLI not found. Installing..."
    npm install -g vercel
fi

if ! command -v git &> /dev/null; then
    echo "❌ Git not found. Please install Git first."
    exit 1
fi

echo "✅ All prerequisites met!"
echo ""

# Check if git repository is initialized
if [ ! -d ".git" ]; then
    echo "🔧 Initializing Git repository..."
    git init
    git add .
    git commit -m "Initial commit - RVCE Campus Store for Vercel"
else
    echo "✅ Git repository ready"
    
    # Check for uncommitted changes
    if ! git diff-index --quiet HEAD --; then
        echo "🔧 Committing latest changes..."
        git add .
        git commit -m "Update for Vercel deployment - $(date)"
    fi
fi
echo ""

# Login to Vercel
echo "🔐 Step 1: Login to Vercel"
echo "This will open your browser or ask for authentication."
echo "If you don't have a Vercel account, create one at: https://vercel.com/signup"
echo ""
read -p "Press Enter to login to Vercel..."

vercel login

echo "✅ Logged in to Vercel successfully!"
echo ""

# Deploy to Vercel
echo "🚀 Step 2: Deploying to Vercel..."
echo ""
echo "Vercel will:"
echo "  ✅ Automatically detect your Python Flask app"
echo "  ✅ Build and optimize for global deployment"
echo "  ✅ Provide HTTPS and global CDN"
echo "  ✅ Give you a live URL instantly"
echo ""
read -p "Press Enter to start deployment..."

# Deploy with Vercel
echo "📤 Deploying your application..."
vercel --prod

echo ""
echo "🎉 DEPLOYMENT COMPLETE! 🎉"
echo "========================="
echo ""

# Get deployment info
echo "📊 Getting deployment information..."
deployment_url=$(vercel ls --limit 1 | grep -o 'https://[^ ]*' | head -1)

if [ -n "$deployment_url" ]; then
    echo "🌍 Your RVCE Campus Store is now live at:"
    echo "   $deployment_url"
    echo ""
    echo "🚀 Features now available globally:"
    echo "  ✅ AI-powered customer support"
    echo "  ✅ Real-time sentiment analysis"
    echo "  ✅ Order tracking and customer lookup"
    echo "  ✅ Technical support for electronics"
    echo "  ✅ Mobile-responsive design"
    echo "  ✅ Global CDN for fast loading"
    echo "  ✅ Automatic HTTPS"
    echo "  ✅ Serverless scaling"
    echo ""
    
    # Open the deployed app
    read -p "Would you like to open your live app? (y/n): " open_app
    if [[ $open_app =~ ^[Yy]$ ]]; then
        if command -v open &> /dev/null; then
            open "$deployment_url"
        elif command -v xdg-open &> /dev/null; then
            xdg-open "$deployment_url"
        else
            echo "Please open this URL in your browser: $deployment_url"
        fi
    fi
else
    echo "⚠️  Could not retrieve deployment URL automatically."
    echo "Please check your Vercel dashboard at: https://vercel.com/dashboard"
fi

echo ""
echo "📋 Useful Vercel commands:"
echo "  View deployments:  vercel ls"
echo "  View logs:         vercel logs"
echo "  Remove project:    vercel remove"
echo "  Deploy again:      vercel --prod"
echo ""

echo "🔄 To update your app in the future:"
echo "  1. Make your changes"
echo "  2. git add ."
echo "  3. git commit -m 'Your update message'"
echo "  4. vercel --prod"
echo ""

echo "🌟 Advanced Vercel features available:"
echo "  • Custom domains (add in Vercel dashboard)"
echo "  • Environment variables (vercel env)"
echo "  • Analytics and monitoring"
echo "  • Automatic deployments from Git"
echo "  • Edge functions for global performance"
echo ""

echo "🎉 Congratulations! Your RVCE Campus Store is now serving customers globally!"
echo "Your AI assistant is powered by Vercel's global edge network for maximum performance!"
echo ""

# Show project info
echo "📊 Project Information:"
vercel ls --limit 1

echo ""
echo "🌍 Your app is now accessible worldwide with:"
echo "  ⚡ Lightning-fast global CDN"
echo "  🔒 Automatic HTTPS encryption"
echo "  📱 Mobile-optimized interface"
echo "  🤖 AI-powered customer support"
echo "  📊 Real-time sentiment analysis"
echo "  🚀 Serverless auto-scaling"
echo ""
echo "Happy customers await! 🎯✨"