# Netlify Deployment - Quick Start

## ✅ What's Been Configured

1. **netlify.toml** - Build configuration file
2. **frontend/public/_redirects** - SPA routing support
3. **Environment Variables** - App uses `VITE_API_BASE_URL`
4. **CORS Configuration** - Backend uses `ALLOWED_ORIGINS` env var

## 🚀 Deployment Steps

### 1. Deploy Backend First
Deploy your FastAPI backend to a hosting service (Heroku, Railway, Render, etc.)

**Backend Environment Variables to Set:**
```bash
ALLOWED_ORIGINS=https://your-site.netlify.app,https://your-custom-domain.com
NEO4J_URI=your_neo4j_uri
NEO4J_USER=your_user
NEO4J_PASSWORD=your_password
OPENAI_API_KEY=your_key
```

### 2. Deploy Frontend to Netlify

**Option A: Via Netlify Dashboard**

1. Go to [Netlify](https://app.netlify.com)
2. Click "Add new site" → "Import an existing project"
3. Connect your Git repository
4. Configure build settings:
   - **Base directory**: (leave empty)
   - **Build command**: `cd frontend && npm install && npm run build`
   - **Publish directory**: `frontend/dist`
5. Click "Show advanced" and add environment variable:
   - **Key**: `VITE_API_BASE_URL`
   - **Value**: `https://your-backend-url.com` (your deployed backend URL)
6. Click "Deploy site"

**Option B: Via Netlify CLI**

```bash
# Install Netlify CLI
npm install -g netlify-cli

# Login
netlify login

# Navigate to frontend
cd frontend

# Initialize
netlify init

# Set environment variable
netlify env:set VITE_API_BASE_URL https://your-backend-url.com

# Deploy
netlify deploy --prod
```

### 3. Update Backend CORS

After you get your Netlify URL (e.g., `https://your-site.netlify.app`), update your backend's `ALLOWED_ORIGINS` environment variable to include it.

## 📝 Environment Variables

### Frontend (Netlify)
- `VITE_API_BASE_URL` - Your backend API URL (required)

### Backend (Your hosting platform)
- `ALLOWED_ORIGINS` - Comma-separated list of frontend URLs (required)
- `NEO4J_URI` - Your Neo4j connection URI
- `NEO4J_USER` - Neo4j username
- `NEO4J_PASSWORD` - Neo4j password
- `OPENAI_API_KEY` - Your OpenAI API key

## 🔍 Testing After Deployment

1. Visit your Netlify URL
2. Open browser console (F12)
3. Check for any CORS errors
4. Try uploading a PDF
5. Try asking a question

## 🐛 Troubleshooting

**Build fails:**
- Check Node version (Netlify uses Node 20 by default)
- Verify all dependencies are in `package.json`
- Check build logs in Netlify dashboard

**API calls fail:**
- Verify `VITE_API_BASE_URL` is set correctly
- Check backend CORS includes your Netlify domain
- Verify backend is running and accessible
- Check browser console for errors

**Routing doesn't work:**
- Ensure `frontend/public/_redirects` exists
- Verify it contains: `/*    /index.html   200`

## 📚 Additional Resources

- [Netlify Documentation](https://docs.netlify.com/)
- [Vite Environment Variables](https://vitejs.dev/guide/env-and-mode.html)
- See `DEPLOYMENT.md` for detailed instructions
