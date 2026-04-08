import { ClerkProvider } from '@clerk/nextjs';
import type { AppProps } from 'next/dist/pages/_app';
import Head from 'next/head';
import '../styles/globals.css';

export default function MyApp({ Component, pageProps }: AppProps) {
  return (
    <ClerkProvider {...pageProps}>
      <Head>
        <title>Consultation Assistant</title>
        <meta
          name="description"
          content="AI-powered consultation summaries"
        />
      </Head>
      <Component {...pageProps} />
    </ClerkProvider>
  );
}