import { Stethoscope, Users } from "lucide-react";
import type { Role } from "../../types";

interface RoleSwitcherProps {
  role: Role;
  onChange: (role: Role) => void;
}

export default function RoleSwitcher({ role, onChange }: RoleSwitcherProps) {
  const options: Array<{ value: Role; label: string; icon: typeof Stethoscope }> = [
    { value: "clinician", label: "Clinician", icon: Stethoscope },
    { value: "care_coordinator", label: "Care Coordinator", icon: Users }
  ];

  return (
    <div className="flex rounded-md border border-line bg-white p-1" aria-label="Current role">
      {options.map((option) => {
        const Icon = option.icon;
        const active = role === option.value;
        return (
          <button
            key={option.value}
            type="button"
            onClick={() => onChange(option.value)}
            className={`flex h-9 items-center gap-2 rounded px-3 text-sm font-medium transition ${
              active ? (role === "clinician" ? "bg-blue-50 text-blue-700" : "bg-teal-50 text-teal-700") : "text-slate-600 hover:bg-slate-50"
            }`}
          >
            <Icon size={16} aria-hidden />
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
