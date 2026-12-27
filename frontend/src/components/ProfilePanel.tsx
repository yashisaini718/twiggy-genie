import { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { profileService } from "../services/profileService";
import type { DietType, UserProfileResponse } from "../types/api";

interface ProfilePanelProps {
  token: string | null;
  profile: UserProfileResponse | null;
  onProfileSaved: (profile: UserProfileResponse) => void;
  onRequireAuth: () => void;
  onNotify: (msg: string, kind: "success" | "error") => void;
}

export function ProfilePanel({
  token,
  profile,
  onProfileSaved,
  onRequireAuth,
  onNotify,
}: ProfilePanelProps) {
  const [city, setCity] = useState(profile?.city ?? "");
  const [diet, setDiet] = useState<DietType>(profile?.diet ?? "veg");
  const [allergensText, setAllergensText] = useState(
    profile?.allergens.join(", ") ?? ""
  );
  const [budget, setBudget] = useState(
    profile ? String(profile.default_budget) : "500"
  );
  const [address, setAddress] = useState(profile?.address ?? "");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (profile) {
      setCity(profile.city);
      setDiet(profile.diet);
      setAllergensText(profile.allergens.join(", "));
      setBudget(String(profile.default_budget));
      setAddress(profile.address ?? "");
    }
  }, [profile]);

  if (!token) {
    return (
      <section className="scroll-pane">
        <div className="card">
          <h3>Sign in required</h3>
          <p className="muted">
            Sign in to view or update your dietary preferences, allergens,
            budget, and delivery address.
          </p>
          <button
            type="button"
            className="btn btn-primary"
            onClick={onRequireAuth}
          >
            Sign in
          </button>
        </div>
      </section>
    );
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setSaving(true);
    try {
      const allergens = allergensText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const saved = await profileService.saveProfile(token, {
        city: city.trim(),
        diet,
        allergens,
        default_budget: Number(budget),
        address: address.trim() || null,
      });
      onProfileSaved(saved);
      onNotify("Profile saved successfully.", "success");
    } catch (err) {
      onNotify(
        err instanceof Error ? err.message : "Failed to save profile.",
        "error"
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="scroll-pane" aria-label="User profile settings">
      <article className="card" style={{ maxWidth: "600px" }}>
        <h2 style={{ margin: 0 }}>Dietary &amp; Delivery Profile</h2>
        <p className="muted" style={{ marginTop: 0 }}>
          Twiggy Genie enforces your diet, allergens, and budget in backend
          services on every search, cart update, and order preview.
        </p>

        <form onSubmit={handleSubmit}>
          <div className="field">
            <label htmlFor="prof-city">City</label>
            <input
              id="prof-city"
              type="text"
              required
              minLength={2}
              value={city}
              onChange={(e) => setCity(e.target.value)}
              placeholder="Bengaluru, Mumbai, Delhi…"
            />
          </div>

          <div className="field">
            <label htmlFor="prof-diet">Dietary preference</label>
            <select
              id="prof-diet"
              value={diet}
              onChange={(e) => setDiet(e.target.value as DietType)}
            >
              <option value="veg">Vegetarian</option>
              <option value="jain">Jain</option>
              <option value="eggetarian">Eggetarian</option>
              <option value="nonveg">Non-vegetarian</option>
            </select>
          </div>

          <div className="field">
            <label htmlFor="prof-allergens">
              Allergens (comma-separated)
            </label>
            <input
              id="prof-allergens"
              type="text"
              value={allergensText}
              onChange={(e) => setAllergensText(e.target.value)}
              placeholder="peanut, dairy, gluten, shellfish"
            />
          </div>

          <div className="field">
            <label htmlFor="prof-budget">Default order budget (₹)</label>
            <input
              id="prof-budget"
              type="number"
              min={1}
              required
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
            />
          </div>

          <div className="field">
            <label htmlFor="prof-address">Delivery address</label>
            <textarea
              id="prof-address"
              rows={2}
              autoComplete="street-address"
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              placeholder="Indiranagar, 100 Feet Road"
            />
            {profile?.latitude != null && profile?.longitude != null && (
              <span className="muted">
                Geocoded: {profile.latitude.toFixed(4)},{" "}
                {profile.longitude.toFixed(4)}
              </span>
            )}
          </div>

          <button type="submit" className="btn btn-primary" disabled={saving}>
            <Save size={16} aria-hidden="true" />
            {saving ? "Saving…" : "Save profile"}
          </button>
        </form>
      </article>
    </section>
  );
}
