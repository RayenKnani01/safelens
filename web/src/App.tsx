import { useEffect, useState } from "react";

export default function App() {
  const [api, setApi] = useState("vérification…");

  useEffect(() => {
    fetch("/api/health")
      .then((r) => r.json())
      .then((d) => setApi(d.status === "ok" ? "connectée" : "erreur"))
      .catch(() => setApi("injoignable"));
  }, []);

  return (
    <main style={{ fontFamily: "Inter, system-ui, sans-serif", padding: 32, color: "#0F1B2D" }}>
      <h1 style={{ marginTop: 0 }}>SafeLens · Back-office HSE</h1>
      <p>API : <strong>{api}</strong></p>
    </main>
  );
}
