"use client";

import { useMemo, useState } from "react";
import { alternarContatado, alternarFavorito, confirmarInteresse, dispararMensagemBusca, dispararMensagemLead, type Lead } from "@/lib/api";

export function LeadsTable({ buscaId, leadsIniciais }: { buscaId: string; leadsIniciais: Lead[] }) {
  const [leads, setLeads] = useState(leadsIniciais);
  const [filtro, setFiltro] = useState("");
  const [soFavoritos, setSoFavoritos] = useState(false);
  const [soNaoContatados, setSoNaoContatados] = useState(false);
  const [disparandoLead, setDisparandoLead] = useState<string | null>(null);
  const [disparandoBatch, setDisparandoBatch] = useState(false);
  const [batchStatus, setBatchStatus] = useState<string | null>(null);

  const totalContatados = leads.filter((l) => l.contatado).length;

  function urlWhatsapp(telefone: string): string {
    const digitos = telefone.replace(/\D/g, "");
    return `https://wa.me/${digitos}`;
  }

  function urlWhatsappDireto(numero: string): string {
    return `https://wa.me/${numero}`;
  }

  const leadsFiltrados = useMemo(() => {
    const termo = filtro.trim().toLowerCase();
    return leads.filter((lead) => {
      if (soFavoritos && !lead.favorito) return false;
      if (soNaoContatados && lead.contatado) return false;
      if (!termo) return true;
      return (
        lead.nome.toLowerCase().includes(termo) ||
        (lead.endereco ?? "").toLowerCase().includes(termo)
      );
    });
  }, [leads, filtro, soFavoritos, soNaoContatados]);

  async function toggleContatado(leadId: string, novoValor: boolean) {
    setLeads((prev) =>
      prev.map((l) => (l.id === leadId ? { ...l, contatado: novoValor } : l))
    );
    try {
      await alternarContatado(buscaId, leadId, novoValor);
    } catch {
      setLeads((prev) =>
        prev.map((l) => (l.id === leadId ? { ...l, contatado: !novoValor } : l))
      );
    }
  }

  async function handleDispararLead(leadId: string) {
    setDisparandoLead(leadId);
    try {
      const leadAtualizado = await dispararMensagemLead(buscaId, leadId);
      setLeads((prev) => prev.map((l) => (l.id === leadId ? leadAtualizado : l)));
    } catch {
      alert("Falha ao disparar mensagem. Verifique a configuração do WhatsApp.");
    } finally {
      setDisparandoLead(null);
    }
  }

  async function handleDispararBatch() {
    if (!confirm("Disparar mensagem para todos os leads sem envio anterior?")) return;
    setDisparandoBatch(true);
    setBatchStatus(null);
    try {
      const status = await dispararMensagemBusca(buscaId);
      setBatchStatus(`Disparando para ${status.disparando} leads. Já enviados: ${status.ja_enviados}. Sem número: ${status.sem_numero}.`);
    } catch {
      setBatchStatus("Falha ao iniciar disparo. Verifique a configuração do WhatsApp.");
    } finally {
      setDisparandoBatch(false);
    }
  }

  async function toggleConfirmouInteresse(leadId: string, novoValor: boolean) {
    setLeads((prev) =>
      prev.map((l) => (l.id === leadId ? { ...l, confirmou_interesse: novoValor } : l))
    );
    try {
      const leadAtualizado = await confirmarInteresse(buscaId, leadId, novoValor);
      setLeads((prev) => prev.map((l) => (l.id === leadId ? leadAtualizado : l)));
    } catch {
      setLeads((prev) =>
        prev.map((l) => (l.id === leadId ? { ...l, confirmou_interesse: !novoValor } : l))
      );
    }
  }

  async function toggleFavorito(leadId: string, novoValor: boolean) {
    setLeads((prev) =>
      prev.map((l) => (l.id === leadId ? { ...l, favorito: novoValor } : l))
    );
    try {
      await alternarFavorito(buscaId, leadId, novoValor);
    } catch {
      setLeads((prev) =>
        prev.map((l) => (l.id === leadId ? { ...l, favorito: !novoValor } : l))
      );
    }
  }

  return (
    <div className="card">
      <div style={{ marginBottom: "0.75rem", fontSize: "0.875rem", color: "var(--color-text-muted, #9ca3af)" }}>
        {totalContatados} de {leads.length} contatados
      </div>
      <div style={{ marginBottom: "0.75rem", display: "flex", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}>
        <button
          onClick={handleDispararBatch}
          disabled={disparandoBatch}
          style={{
            padding: "0.4rem 0.9rem",
            background: disparandoBatch ? "#374151" : "#16a34a",
            color: "#fff",
            border: "none",
            borderRadius: "0.375rem",
            cursor: disparandoBatch ? "not-allowed" : "pointer",
            fontSize: "0.85rem",
            fontWeight: 600,
          }}
        >
          {disparandoBatch ? "Disparando..." : "📤 Disparar para todos"}
        </button>
        {batchStatus && (
          <span style={{ fontSize: "0.8rem", color: "var(--color-text-muted, #9ca3af)" }}>
            {batchStatus}
          </span>
        )}
      </div>
      <div className="table-controls">
        <input
          className="filter-input"
          placeholder="Filtrar por nome ou endereço..."
          value={filtro}
          onChange={(e) => setFiltro(e.target.value)}
        />
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={soFavoritos}
            onChange={(e) => setSoFavoritos(e.target.checked)}
          />
          Só favoritos
        </label>
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={soNaoContatados}
            onChange={(e) => setSoNaoContatados(e.target.checked)}
          />
          Só não contatados
        </label>
      </div>

      {leadsFiltrados.length === 0 ? (
        <div className="empty-state">Nenhum lead corresponde ao filtro.</div>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
            <tr>
              <th></th>
              <th>Contatado</th>
              <th>Confirmou</th>
              <th>2º Contato</th>
              <th>Enviar</th>
              <th>Nome</th>
              <th>Telefone</th>
              <th>WhatsApp direto</th>
              <th>Endereço</th>
              <th>E-mail</th>
              <th>Instagram</th>
              <th>Facebook</th>
              <th>Maps</th>
              <th>LinkedIn</th>
            </tr>
          </thead>
          <tbody>
            {leadsFiltrados.map((lead) => (
              <tr key={lead.id} style={lead.contatado ? { background: "rgba(234, 179, 8, 0.15)" } : undefined}>
                <td style={{ textAlign: "center" }}>
                  <input
                    type="checkbox"
                    checked={lead.contatado}
                    onChange={(e) => toggleContatado(lead.id, e.target.checked)}
                    title={lead.contatado ? "Desmarcar contatado" : "Marcar como contatado"}
                    style={{ width: "1rem", height: "1rem", cursor: "pointer", accentColor: "#ca8a04" }}
                  />
                </td>
                <td style={{ textAlign: "center" }}>
                  <input
                    type="checkbox"
                    checked={lead.confirmou_interesse}
                    onChange={(e) => toggleConfirmouInteresse(lead.id, e.target.checked)}
                    title={lead.confirmou_interesse ? "Desmarcar confirmação" : "Lead confirmou interesse"}
                    style={{ width: "1rem", height: "1rem", cursor: "pointer", accentColor: "#16a34a" }}
                  />
                </td>
                <td style={{ textAlign: "center" }}>
                  {lead.segundo_contato_enviado_em ? (
                    <span
                      title={`2º contato enviado em ${new Date(lead.segundo_contato_enviado_em + "Z").toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo" })}`}
                      style={{ fontSize: "1rem" }}
                    >
                      ✅
                    </span>
                  ) : lead.confirmou_interesse ? (
                    <span style={{ fontSize: "0.75rem", color: "#ca8a04" }}>aguardando...</span>
                  ) : (
                    "—"
                  )}
                </td>
                <td style={{ textAlign: "center" }}>
                  {lead.mensagem_enviada_em ? (
                    <span
                      title={`Enviada em ${new Date(lead.mensagem_enviada_em + "Z").toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo" })}`}
                      style={{ fontSize: "1rem" }}
                    >
                      ✅
                    </span>
                  ) : (
                    <button
                      onClick={() => handleDispararLead(lead.id)}
                      disabled={disparandoLead === lead.id || !(lead.whatsapp_direto || lead.telefone)}
                      title={lead.whatsapp_direto || lead.telefone ? "Enviar mensagem" : "Sem número"}
                      style={{
                        background: "none",
                        border: "none",
                        cursor: lead.whatsapp_direto || lead.telefone ? "pointer" : "not-allowed",
                        fontSize: "1rem",
                        opacity: lead.whatsapp_direto || lead.telefone ? 1 : 0.3,
                      }}
                    >
                      {disparandoLead === lead.id ? "⏳" : "📤"}
                    </button>
                  )}
                </td>
                <td>
                  <button
                    className="favorite-btn"
                    onClick={() => toggleFavorito(lead.id, !lead.favorito)}
                    aria-label={lead.favorito ? "Remover favorito" : "Favoritar"}
                    title={lead.favorito ? "Remover favorito" : "Favoritar"}
                  >
                    {lead.favorito ? "★" : "☆"}
                  </button>
                </td>
                <td>
                  {lead.nome}
                  {lead.fonte !== "google_places" && (
                    <span className="badge" title="Encontrado via fonte alternativa (OpenStreetMap)">
                      {lead.fonte.toUpperCase()}
                    </span>
                  )}
                </td>
                <td>
                  {lead.telefone ? (
                    <a
                      href={urlWhatsapp(lead.telefone)}
                      target="_blank"
                      rel="noreferrer"
                      className="whatsapp-link"
                    >
                      {lead.telefone}
                    </a>
                  ) : (
                    "—"
                  )}
                </td>
                <td>
                  {lead.whatsapp_direto ? (
                    <a
                      href={urlWhatsappDireto(lead.whatsapp_direto)}
                      target="_blank"
                      rel="noreferrer"
                      className="whatsapp-link"
                    >
                      abrir
                    </a>
                  ) : (
                    "—"
                  )}
                </td>
                <td>{lead.endereco ?? "—"}</td>
                <td>
                  {lead.email ? (
                    <a href={`mailto:${lead.email}`}>{lead.email}</a>
                  ) : (
                    "—"
                  )}
                </td>
                <td>
                  {lead.instagram ? (
                    <a href={lead.instagram} target="_blank" rel="noreferrer">
                      abrir
                    </a>
                  ) : (
                    "—"
                  )}
                </td>
                <td>
                  {lead.facebook ? (
                    <a href={lead.facebook} target="_blank" rel="noreferrer">
                      abrir
                    </a>
                  ) : (
                    "—"
                  )}
                </td>
                <td>
                  {lead.link_perfil ? (
                    <a href={lead.link_perfil} target="_blank" rel="noreferrer">
                      abrir
                    </a>
                  ) : (
                    "—"
                  )}
                </td>
                <td>
                  {lead.linkedin ? (
                    <a href={lead.linkedin} target="_blank" rel="noreferrer">
                      abrir
                    </a>
                  ) : (
                    "—"
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      )}
    </div>
  );
}
