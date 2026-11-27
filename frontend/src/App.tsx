import { useEffect, useState } from "react";

export default function App() {
  const [status, setStatus] = useState("checking...");

  useEffect(() => {
    fetch("/api/health")
      .then((r) => r.json())
      .then((d) => setStatus(d.status))
      .catch(() => setStatus("backend unreachable"));
  }, []);

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50">
      <div className="rounded-2xl bg-white p-8 shadow-lg">
        <h1 className="text-3xl font-semibold text-teal-700">Careline</h1>
        <p className="mt-2 text-slate-600">Backend: {status}</p>
      </div>
    </div>
  );
}
