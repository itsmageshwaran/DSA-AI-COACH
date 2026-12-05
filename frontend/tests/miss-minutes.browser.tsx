// An offline browser entry for restricted environments. Uses the actual product components.
import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { AuthProvider } from '../src/features/auth/AuthContext';
import { ThemeProvider } from '../src/features/theme/ThemeContext';
import { MissMinutesPreviewPage } from '../src/pages/MissMinutesPreviewPage';
import App from '../src/App';
import '../src/index.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          {window.location.pathname === '/dev/miss-minutes' ? <MissMinutesPreviewPage /> : <App />}
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  </React.StrictMode>,
);
