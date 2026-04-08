"use client";

import {
  SignInButton,
  SignedIn,
  SignedOut,
  UserButton,
} from "@clerk/nextjs";
import ConsultationForm from "@/components/ConsultationForm";

export default function Product() {
  return (
    <main className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 dark:from-gray-900 dark:to-gray-800">
      <div className="absolute top-4 right-4">
        <UserButton showName />
      </div>

      <SignedIn>
        <ConsultationForm />
      </SignedIn>
      <SignedOut>
        <div className="container mx-auto px-4 py-24 text-center max-w-md">
          <h1 className="text-2xl font-semibold text-gray-900 dark:text-gray-100 mb-4">
            Sign in to continue
          </h1>
          <SignInButton mode="modal">
            <button
              type="button"
              className="bg-blue-600 hover:bg-blue-700 text-white font-medium py-2 px-6 rounded-lg"
            >
              Sign in
            </button>
          </SignInButton>
        </div>
      </SignedOut>
    </main>
  );
}
