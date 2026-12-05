# 🔧 Heroku Deployment Troubleshooting Guide

## 🚨 Common Issues and Solutions

### **Issue 1: "App name is already taken"**
**Problem:** The app name you chose is already used by someone else.

**Solution:**
```bash
# Try variations of your name:
heroku create rvce-campus-store-2024
heroku create supportx-ai-rvce-$(whoami)
heroku create my-campus-store-$(date +%s)
```

### **Issue 2: "Heroku CLI not found"**
**Problem:** Heroku CLI is not installed.

**Solution for macOS:**
```bash
# Install using Homebrew
brew tap heroku/brew && brew install heroku

# Verify installation
heroku --version
```

### **Issue 3: "Git repository not found"**
**Problem:** No Git repository initialized.

**Solution:**
```bash
git init
git add .
git commit -m "Initial commit"
```

### **Issue 4: "Push rejected, no Cedar-supported app detected"**
**Problem:** Heroku can't detect your app type.

**Solution:**
Make sure these files exist:
- `requirements_production.txt` ✅ (Already created)
- `Procfile` ✅ (Already created)
- `runtime.txt` ✅ (Already created)

### **Issue 5: "Application Error (H10)"**
**Problem:** App crashed during startup.

**Check logs:**
```bash
heroku logs --tail --app your-app-name
```

**Common fixes:**
```bash
# Ensure web dyno is running
heroku ps:scale web=1 --app your-app-name

# Restart the app
heroku restart --app your-app-name
```

### **Issue 6: "Module not found" errors**
**Problem:** Missing dependencies.

**Solution:**
```bash
# Make sure you're using production requirements
# The file requirements_production.txt should be in your root directory
cat requirements_production.txt

# If missing, create it:
pip freeze > requirements_production.txt
```

### **Issue 7: "Permission denied" during deployment**
**Problem:** Git permissions or authentication issues.

**Solution:**
```bash
# Re-authenticate with Heroku
heroku login

# Check git remotes
git remote -v

# Re-add Heroku remote if needed
heroku git:remote -a your-app-name
```

### **Issue 8: "Slug size too large"**
**Problem:** Your app is too big for Heroku.

**Solution:**
```bash
# Check what's being uploaded
git ls-files | wc -l

# Make sure .gitignore excludes large files
echo "*.log" >> .gitignore
echo "__pycache__/" >> .gitignore
echo ".venv/" >> .gitignore
```

## 🔍 **Debugging Commands**

### **Check App Status**
```bash
heroku ps --app your-app-name
```

### **View Real-time Logs**
```bash
heroku logs --tail --app your-app-name
```

### **Check Environment Variables**
```bash
heroku config --app your-app-name
```

### **Restart Application**
```bash
heroku restart --app your-app-name
```

### **Check Dyno Usage**
```bash
heroku ps:scale --app your-app-name
```

## 🆘 **Emergency Recovery**

### **If Deployment Completely Fails:**

1. **Delete the app and start over:**
```bash
heroku apps:destroy your-app-name --confirm your-app-name
```

2. **Run the automated script:**
```bash
./heroku_deploy_manual.sh
```

### **If App Won't Start:**

1. **Check the logs first:**
```bash
heroku logs --tail --app your-app-name
```

2. **Try scaling down and up:**
```bash
heroku ps:scale web=0 --app your-app-name
heroku ps:scale web=1 --app your-app-name
```

3. **Check your Procfile:**
```bash
cat Procfile
# Should contain: web: gunicorn --config gunicorn.conf.py app_production:app
```

## 📞 **Getting Help**

### **Heroku Support Resources:**
- **Documentation:** https://devcenter.heroku.com/
- **Status Page:** https://status.heroku.com/
- **Community:** https://help.heroku.com/

### **Check These First:**
1. ✅ All required files exist (Procfile, requirements_production.txt, runtime.txt)
2. ✅ Git repository is initialized and committed
3. ✅ Heroku CLI is installed and you're logged in
4. ✅ App name is unique and valid
5. ✅ Environment variables are set correctly

## 🎯 **Success Checklist**

After successful deployment, verify:

- [ ] App opens in browser without errors
- [ ] Chat interface loads properly
- [ ] Can send and receive messages
- [ ] Sentiment analysis works
- [ ] Order tracking functions
- [ ] No console errors in browser
- [ ] HTTPS certificate is valid

## 🔄 **Future Updates**

To update your deployed app:

```bash
# Make your changes
git add .
git commit -m "Update: describe your changes"
git push heroku main

# Check deployment
heroku logs --tail --app your-app-name
```

## 🌟 **Optimization Tips**

### **Improve Performance:**
```bash
# Add more dynos (costs money)
heroku ps:scale web=2 --app your-app-name

# Add database for better session storage
heroku addons:create heroku-postgresql:mini --app your-app-name
```

### **Monitor Your App:**
```bash
# Check metrics
heroku logs --tail --app your-app-name | grep "INFO"

# Monitor dyno usage
heroku ps --app your-app-name
```

---

## 🚀 **Quick Recovery Command**

If everything fails, run this complete reset:

```bash
# Complete fresh deployment
./heroku_deploy_manual.sh
```

This script will walk you through the entire process step by step, handling all common issues automatically.

**Remember: Your app is production-ready and tested. Most issues are configuration-related and easily fixable!** 🎉