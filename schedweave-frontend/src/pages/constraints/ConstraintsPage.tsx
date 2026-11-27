import { useCallback, useEffect, useState } from "react";
import { Check, Save } from "lucide-react";
import {
  approvePolicy,
  createPolicy,
  fetchPolicies,
  type ApiPolicy,
} from "@/api/resources";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";
import { ConstraintListCard } from "@/pages/constraints/ConstraintListCard";
import { ConstraintOverviewCards } from "@/pages/constraints/ConstraintOverviewCards";

export function ConstraintsPage() {
  const [policies, setPolicies] = useState<ApiPolicy[]>([]);
  const [selectedPolicyId, setSelectedPolicyId] = useState<number | null>(null);
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const loadPolicies = useCallback(async () => {
    try {
      const list = await fetchPolicies();
      setPolicies(list);
      const active = list.find((p) => p.status === "Approved") ?? list[0] ?? null;
      if (active) {
        setSelectedPolicyId((prev) =>
          prev && list.some((p) => p.id === prev) ? prev : active.id,
        );
      }
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load policies.");
    }
  }, []);

  useEffect(() => {
    void loadPolicies();
  }, [loadPolicies]);

  const activePolicy =
    policies.find((p) => p.id === selectedPolicyId) ?? policies[0] ?? null;

  useEffect(() => {
    if (!activePolicy) return;
    const nextWeights: Record<string, number> = {};
    for (const r of activePolicy.rules) {
      if (r.severity === "Soft") {
        nextWeights[r.rule_key] = r.weight ?? 50;
      }
    }
    setWeights(nextWeights);
  }, [activePolicy]);

  const handleWeightChange = (code: string, weight: number) => {
    setWeights((prev) => ({ ...prev, [code]: weight }));
  };

  const handleSaveNewVersion = async () => {
    if (!activePolicy) return;
    setSaving(true);
    setStatusMessage(null);
    try {
      const basePrefix = activePolicy.version_tag.replace(/\.\d+$/, "");
      const nextTag = `${basePrefix}.${policies.length + 1}`;
      const updatedRules = activePolicy.rules.map((r) =>
        r.severity === "Soft"
          ? { ...r, weight: weights[r.rule_key] ?? r.weight ?? 50 }
          : r,
      );
      const created = await createPolicy({
        term_id: activePolicy.term_id,
        version_tag: nextTag,
        description: activePolicy.description ?? "Updated soft constraint weights",
        preset_name: activePolicy.preset_name,
        rules: updatedRules,
      });
      setStatusMessage(`Created new policy snapshot ${created.version_tag} (Draft).`);
      await loadPolicies();
      setSelectedPolicyId(created.id);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to save policy.");
    } finally {
      setSaving(false);
    }
  };

  const handleApprovePolicy = async () => {
    if (!activePolicy) return;
    setSaving(true);
    setStatusMessage(null);
    try {
      const res = await approvePolicy(activePolicy.id);
      setStatusMessage(res.message);
      await loadPolicies();
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Approval failed.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader
        page="constraints"
        action={
          <>
            {activePolicy && (
              <Badge
                tone={
                  activePolicy.status === "Approved"
                    ? "success"
                    : activePolicy.status === "Draft"
                      ? "warning"
                      : "neutral"
                }
              >
                {activePolicy.version_tag} · {activePolicy.status}
              </Badge>
            )}
            {activePolicy && activePolicy.status !== "Approved" && (
              <Button
                variant="secondary"
                icon={<Check size={15} />}
                disabled={saving}
                onClick={handleApprovePolicy}
              >
                Approve snapshot
              </Button>
            )}
            <Button
              icon={<Save size={15} />}
              disabled={saving || !activePolicy}
              onClick={handleSaveNewVersion}
            >
              {saving ? "Saving…" : "Save new version"}
            </Button>
          </>
        }
      />
      {statusMessage && (
        <div className="notice">
          <span className="notice-dot" />
          <strong>Policy</strong>
          <span>{statusMessage}</span>
        </div>
      )}
      <ConstraintOverviewCards
        policy={activePolicy}
        policies={policies}
        onSelectPolicy={setSelectedPolicyId}
      />
      <ConstraintListCard
        rules={activePolicy?.rules ?? []}
        weights={weights}
        onWeightChange={handleWeightChange}
      />
    </>
  );
}
