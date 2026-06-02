import { ShieldCheck } from "lucide-react";
import type { Mode, Role } from "../../types";
import ModeToggle from "./ModeToggle";
import RoleSwitcher from "./RoleSwitcher";

interface HeaderProps {
  role: Role;
  mode: Mode;
  onRoleChange: (role: Role) => void;
  onModeChange: (mode: Mode) => void;
}

export default function Header({ role, mode, onRoleChange, onModeChange }: HeaderProps) {
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-mist/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-col gap-4 px-5 py-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center rounded-md bg-ink text-white">
            <ShieldCheck size={22} aria-hidden />
          </div>
          <div>
            <h1 className="text-xl font-semibold tracking-normal text-ink">CareIQ</h1>
            <p className="text-sm text-slate-600">Governed clinical intelligence</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <RoleSwitcher role={role} onChange={onRoleChange} />
          <ModeToggle mode={mode} onChange={onModeChange} />
        </div>
      </div>
    </header>
  );
}
