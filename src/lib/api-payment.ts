import axios, { InternalAxiosRequestConfig, AxiosError } from "axios";

const getAccessToken = (): string | null => {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("accessToken");
};

const isDevelopment = process.env.NODE_ENV === "development";
const isPaymentDisabled = process.env.NEXT_PUBLIC_DISABLE_PAYMENT_API === "true";

const api = axios.create({
  baseURL:
    process.env.NEXT_PUBLIC_PAYMENT_SYSTEM_URL ||
    "https://payment-qa-svc.shothik.ai",
  timeout: isDevelopment ? 5000 : 30000,
});

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const accessToken = getAccessToken();
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }
  return config;
});

// In development, gracefully handle payment API failures
api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (isDevelopment || isPaymentDisabled) {
      const url = error.config?.url || "";
      
      // Return mock data for common payment endpoints in development
      if (url.includes("/api/user-wallets/self") || url.includes("/api/user-wallets/give-initial-package")) {
        console.warn("[Payment API] Using mock wallet data in development");
        return Promise.resolve({ 
          data: { token: 1000, package: "free", features: [] },
          status: 200,
        });
      }
      
      if (url.includes("/api/feature-endpoints/public") || url.includes("/api/features/public")) {
        console.warn("[Payment API] Using mock features data in development");
        return Promise.resolve({ 
          data: { data: [], total: 0 },
          status: 200,
        });
      }
      
      // For other payment endpoints, return empty success
      console.warn("[Payment API] Mocking response for:", url);
      return Promise.resolve({ data: {}, status: 200 });
    }
    
    return Promise.reject(error);
  }
);

export default api;
