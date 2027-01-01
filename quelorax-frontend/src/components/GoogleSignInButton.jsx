import { useEffect, useRef, useState } from "react";

const CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID;

/**
 * Keeps our custom pill/dark-mode Google button UI visible while placing
 * Google's real Identity Services button as a near-invisible (opacity 0.001)
 * click target directly on top so clicks open Google's popup reliably.
 */
export default function GoogleSignInButton({ onCredential, onError, label = "Continue with Google" }) {
  const containerRef = useRef(null);
  const googleBtnRef = useRef(null);
  const onCredentialRef = useRef(onCredential);
  const onErrorRef = useRef(onError);
  const [ready, setReady] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);

  onCredentialRef.current = onCredential;
  onErrorRef.current = onError;

  useEffect(() => {
    if (!CLIENT_ID) return;

    let cancelled = false;

    const setup = () => {
      if (cancelled || !window.google?.accounts?.id || !googleBtnRef.current) return;
      window.google.accounts.id.initialize({
        client_id: CLIENT_ID,
        callback: (response) => {
          if (response?.credential) onCredentialRef.current?.(response.credential);
          else onErrorRef.current?.("Google sign-in did not return a credential");
        },
      });
      const width = Math.max(260, Math.min(400, containerRef.current?.offsetWidth || 380));
      googleBtnRef.current.innerHTML = "";
      window.google.accounts.id.renderButton(googleBtnRef.current, {
        type: "standard",
        shape: "pill",
        theme: "outline",
        size: "large",
        width,
      });
      setReady(true);
      setLoadFailed(false);
    };

    if (window.google?.accounts?.id) {
      setup();
    } else {
      const interval = setInterval(() => {
        if (window.google?.accounts?.id) {
          clearInterval(interval);
          setup();
        }
      }, 100);
      const timeout = setTimeout(() => {
        clearInterval(interval);
        if (!cancelled && !window.google?.accounts?.id) {
          setLoadFailed(true);
        }
      }, 6000);
      return () => {
        cancelled = true;
        clearInterval(interval);
        clearTimeout(timeout);
      };
    }

    return () => {
      cancelled = true;
    };
  }, []);

  const handleFallbackClick = () => {
    if (!CLIENT_ID) {
      onErrorRef.current?.("Google sign-in isn't connected yet — add VITE_GOOGLE_CLIENT_ID to .env to enable it.");
      return;
    }
    if (loadFailed) {
      onErrorRef.current?.("Google Sign-In script was blocked or failed to load. Check ad/tracker blockers or internet connection and refresh.");
      return;
    }
    onErrorRef.current?.("Google Sign-In is still loading — please wait a moment and try again.");
  };

  return (
    <div ref={containerRef} className="group relative w-full overflow-hidden rounded-full">
      {/* Real Google button overlay (non-zero opacity so browsers allow iframe clicks cleanly) */}
      <div
        ref={googleBtnRef}
        style={{ opacity: 0.001 }}
        className={
          ready
            ? "absolute inset-0 z-10 flex items-center justify-center cursor-pointer scale-y-125"
            : "hidden"
        }
        aria-hidden="true"
      />
      <button
        type="button"
        onClick={handleFallbackClick}
        className={`w-full inline-flex items-center justify-center gap-2.5 py-2.5 rounded-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm font-semibold text-slate-700 dark:text-slate-200 shadow-sm group-hover:shadow-md group-hover:border-slate-300 dark:group-hover:border-slate-600 transition ${
          ready ? "pointer-events-none" : ""
        }`}
      >
        <GoogleLogo />
        {label}
      </button>
    </div>
  );
}

function GoogleLogo() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" xmlns="http://www.w3.org/2000/svg">
      <path fill="#4285F4" d="M17.64 9.2c0-.64-.06-1.25-.16-1.84H9v3.48h4.84a4.14 4.14 0 0 1-1.8 2.72v2.26h2.91c1.7-1.57 2.69-3.88 2.69-6.62z" />
      <path fill="#34A853" d="M9 18c2.43 0 4.47-.8 5.96-2.18l-2.91-2.26c-.81.54-1.84.86-3.05.86-2.35 0-4.34-1.58-5.05-3.71H.96v2.33A9 9 0 0 0 9 18z" />
      <path fill="#FBBC05" d="M3.95 10.71A5.4 5.4 0 0 1 3.67 9c0-.6.1-1.18.28-1.71V4.96H.96A9 9 0 0 0 0 9c0 1.45.35 2.83.96 4.04l2.99-2.33z" />
      <path fill="#EA4335" d="M9 3.58c1.32 0 2.51.45 3.44 1.35l2.58-2.58C13.46.89 11.43 0 9 0A9 9 0 0 0 .96 4.96l2.99 2.33C4.66 5.16 6.65 3.58 9 3.58z" />
    </svg>
  );
}
