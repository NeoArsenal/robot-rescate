'use client';
import dynamic from 'next/dynamic';

const Dashboard = dynamic(() => import('./Dashboard'), {
  ssr: false,
  loading: () => (
    <main className="min-h-screen bg-[#121314] flex items-center justify-center text-[13px] text-[#8a8780]">
      Cargando estación de operador…
    </main>
  ),
});

export default function Page() {
  return <Dashboard />;
}
