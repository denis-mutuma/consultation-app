This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/pages/api-reference/create-next-app).

## Getting Started

Run the development server:

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) to view the app.

The main UI lives in `pages/index.tsx` and `pages/product.tsx`. Edits hot-reload in development.

### API (Python)

The backend runs separately:

```bash
npm run api
```

Configure environment in a `.env` file in the project root (see your team’s secrets policy; `.env` is gitignored).

## Learn More

- [Next.js Documentation](https://nextjs.org/docs)
- [Next.js deployment documentation](https://nextjs.org/docs/pages/building-your-application/deploying) — applies when deploying to AWS or other hosts

This project uses [static export](https://nextjs.org/docs/pages/building-your-application/deploying/static-exports) (`output: 'export'` in `next.config.ts`), which suits hosting the frontend on S3/CloudFront or similar.
