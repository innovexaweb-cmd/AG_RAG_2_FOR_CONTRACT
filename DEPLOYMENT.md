# Deployment Guide for Netlify

This guide will help you deploy the Legal Detective frontend to Netlify.

## Prerequisites

1. A Netlify account (sign up at https://www.netlify.com)
2. Your backend API deployed and accessible (FastAPI backend)
3. Git repository with your code

## Step 1: Deploy Backend First

Before deploying the frontend, ensure your FastAPI backend is deployed and accessible. You can use:
- **Heroku** (recommended for Python apps)
- **Railway**
- **Render**
- **AWS/GCP/Azure**
- Or any other Python hosting service

Make sure your backend:
- Has CORS enabled for your Netlify domain
- Is accessible via HTTPS
- Has all environment variables configured

## Step 2: Prepare Frontend for Deployment

1. **Update API Base URL**:
   - The app uses `VITE_API_BASE_URL` environment variable
   - For local development, it defaults to `http://localhost:8000`
   - For production, you'll set this in Netlify

2. **Build the frontend locally (optional, for testing)**:
   ```bash
   cd frontend
   npm install
   npm run build
   ```

## Step 3: Deploy to Netlify

### Option A: Deploy via Netlify Dashboard

1. **Login to Netlify** and click "Add new site" → "Import an existing project"

2. **Connect your Git repository** (GitHub, GitLab, or Bitbucket)

3. **Configure build settings**:
   - **Base directory**: Leave empty (or set to `frontend` if your repo root is the project root)
   - **Build command**: `cd frontend && npm install && npm run build`
   - **Publish directory**: `frontend/dist`

4. **Set Environment Variables**:
   - Go to Site settings → Environment variables
   - Add: `VITE_API_BASE_URL` = `https://your-backend-api-url.com`
   - Replace with your actual backend API URL

5. **Deploy**: Click "Deploy site"

### Option B: Deploy via Netlify CLI

1. **Install Netlify CLI**:
   ```bash
   npm install -g netlify-cli
   ```

2. **Login to Netlify**:
   ```bash
   netlify login
   ```

3. **Initialize and deploy**:
   ```bash
   cd frontend
   netlify init
   netlify deploy --prod
   ```

4. **Set environment variable**:
   ```bash
   netlify env:set VITE_API_BASE_URL https://your-backend-api-url.com
   ```

## Step 4: Configure CORS on Backend

Make sure your FastAPI backend allows requests from your Netlify domain:

```python
# In main.py
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",  # Local development
        "https://your-site.netlify.app",  # Your Netlify domain
        "https://your-custom-domain.com"  # Custom domain if you have one
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

## Step 5: Update Environment Variables

After deployment, update environment variables in Netlify:
1. Go to Site settings → Environment variables
2. Add/update `VITE_API_BASE_URL` with your backend URL
3. Redeploy the site

## Troubleshooting

### Build Fails
- Check that all dependencies are in `package.json`
- Ensure Node version is compatible (Netlify uses Node 20 by default)
- Check build logs in Netlify dashboard

### API Calls Fail
- Verify `VITE_API_BASE_URL` is set correctly
- Check CORS settings on backend
- Verify backend is accessible and running
- Check browser console for errors

### Routing Issues
- The `_redirects` file should handle SPA routing
- If pages don't load, check that `_redirects` is in `frontend/public/`

### PDF Viewer Not Working
- Ensure backend `/pdf/{file_id}` endpoint is accessible
- Check CORS headers on PDF endpoint
- Verify PDF files are being served correctly

## Custom Domain

To use a custom domain:
1. Go to Site settings → Domain management
2. Add your custom domain
3. Follow DNS configuration instructions
4. Update CORS on backend to include your custom domain

## Continuous Deployment

Netlify automatically deploys when you push to your connected Git repository. Each push to `main` branch will trigger a new deployment.

## Environment Variables Reference

| Variable | Description | Example |
|----------|-------------|---------|
| `VITE_API_BASE_URL` | Backend API base URL | `https://api.example.com` |

## Notes

- The frontend is a static site, so only the React app is deployed to Netlify
- The backend (FastAPI) must be deployed separately
- All API calls are made to the backend URL specified in `VITE_API_BASE_URL`
- Make sure your backend is publicly accessible and has proper CORS configuration
