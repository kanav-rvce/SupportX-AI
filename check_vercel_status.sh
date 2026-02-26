#!/bin/bash

echo "🔍 Checking Vercel Deployment Status..."
echo ""

echo "📡 Fetching current deployment..."
CONTENT=$(curl -s https://supportx-ai.vercel.app)

echo ""
echo "🎨 Checking for new UI elements..."

if echo "$CONTENT" | grep -q "fa-headset"; then
    echo "✅ Headset icon found - NEW DESIGN DEPLOYED!"
else
    echo "❌ Still showing robot icon - OLD DESIGN"
fi

if echo "$CONTENT" | grep -q "Sentiment Analysis Active"; then
    echo "✅ Sentiment badge found - NEW DESIGN DEPLOYED!"
else
    echo "❌ Sentiment badge missing - OLD DESIGN"
fi

if echo "$CONTENT" | grep -q "v=2.0"; then
    echo "✅ Version parameter found - CACHE BUSTING ACTIVE!"
else
    echo "❌ No version parameter - CACHE ISSUE"
fi

echo ""
echo "🔗 URLs to check:"
echo "   Production: https://supportx-ai.vercel.app"
echo "   GitHub: https://github.com/kanav-rvce/SupportX-AI"
echo "   Vercel Dashboard: https://vercel.com/dashboard"
echo ""
echo "💡 If still showing old design:"
echo "   1. Wait 2-3 minutes for deployment"
echo "   2. Hard refresh: Cmd+Shift+R (Mac) or Ctrl+Shift+R (Windows)"
echo "   3. Try incognito mode"
echo "   4. Check Vercel dashboard for deployment status"
