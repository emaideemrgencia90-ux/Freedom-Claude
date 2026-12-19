(() => {
  const $ = (id) => document.getElementById(id);
  const button = document.createElement("button");
  button.type = "button";
  button.id = "diagnoseProvider";
  button.className = "secondary";
  button.textContent = "Diagnosticar conexão";
  $("discoverModels").parentElement.appendChild(button);

  const labels = {
    ok: "Conexão confirmada",
    missing_key: "Chave de API ausente",
    invalid_credentials: "Chave recusada ou sem permissão",
    billing_limit: "Limite de cobrança/créditos",
    rate_limited: "Limite temporário de requisições",
    catalog_unavailable: "Catálogo de modelos indisponível",
    network_error: "Falha de rede",
    provider_unavailable: "Provedor indisponível",
    provider_error: "Falha na consulta ao provedor"
  };

  button.addEventListener("click", async () => {
    const provider = $("provider").value;
    let key = $("apiKey").value.trim();
    if (!key) {
      try {
        const saved = JSON.parse(localStorage.getItem("freedomClaude.providers.v1") || "{}");
        key = saved[provider]?.key || "";
      } catch {}
    }

    const headers = {};
    const gatewayKey = $("gatewayKey").value.trim();
    if (gatewayKey) headers.Authorization = "Bearer " + gatewayKey;
    if (key) headers["X-Provider-Key"] = key;

    const output = $("modelStatus");
    button.disabled = true;
    output.textContent = "Verificando acesso ao catálogo do provedor…";
    output.className = "status";

    try {
      const response = await fetch("/api/providers/" + encodeURIComponent(provider) + "/diagnostics", { headers });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "HTTP " + response.status);

      output.textContent = (labels[data.status] || "Diagnóstico concluído") + ": " + data.message;
      output.className = "status " + (data.status === "ok" ? "good" : "bad");

      if (data.status === "ok" && Array.isArray(data.models)) {
        const list = $("modelSuggestions");
        list.replaceChildren();
        data.models.forEach((id) => {
          const option = document.createElement("option");
          option.value = id;
          list.appendChild(option);
        });
      }
    } catch (error) {
      output.textContent = "Não foi possível concluir o diagnóstico: " + error.message;
      output.className = "status bad";
    } finally {
      button.disabled = false;
    }
  });
})();
