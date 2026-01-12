# Quick Deployment Checklist

## For Netlify Frontend Deployment:

1. ✅ **netlify.toml** - Created with build configuration
2. ✅ **frontend/public/_redirects** - Created for SPA routing
3. ✅ **Environment Variables** - App uses `VITE_API_BASE_URL`
4. ✅ **CORS Configuration** - Backend updated to use `ALLOWED_ORIGINS` env var

## Steps to Deploy:

### 1. Deploy Backend First
Deploy your FastAPI backend to Heroku/Railway/Render/etc.

### 2. Set Backend Environment Variable
```bash
# On your backend hosting platform, set:
ALLOWED_ORIGINS=https://your-site.netlify.app,https://your-custom-domain.com
```

### 3. Deploy Frontend to Netlify
1. Connect your Git repo to Netlify
2. Set build settings:
   - Build command: `cd frontend && npm install && npm run build`
   - Publish directory: `frontend/dist`
3. Set environment variable:
   - `VITE_API_BASE_URL` = `https://your-backend-url.com`

### 4. Update Backend CORS
After getting your Netlify URL, update backend `ALLOWED_ORIGINS` to include it.

## Files Created:
- `netlify.toml` - Netlify configuration
- `frontend/public/_redirects` - SPA routing
- `DEPLOYMENT.md` - Detailed deployment guide
- `frontend/.env.example` - Environment variable template
