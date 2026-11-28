"use client";
import PredictNotification from "@/components/layout/PredictNotification";

export default function ClientProviders({ children }) {
  return (
    <>
      {children}
      <PredictNotification />
    </>
  );
}
