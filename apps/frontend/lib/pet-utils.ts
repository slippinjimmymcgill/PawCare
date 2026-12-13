import type { PetSpecies } from "./types";

export interface SpeciesDisplay {
  emoji: string;
  label: string;
  iconClass: string;
  badgeClass: string;
}

export const SPECIES_DISPLAY: Record<PetSpecies, SpeciesDisplay> = {
  dog: {
    emoji: "🐕",
    label: "Dog",
    iconClass:
      "bg-gradient-to-br from-cyan-100 to-teal-100 text-cyan-800 ring-4 ring-cyan-50",
    badgeClass: "bg-cyan-100 text-cyan-800 ring-1 ring-cyan-800/10",
  },
  cat: {
    emoji: "🐈",
    label: "Cat",
    iconClass:
      "bg-gradient-to-br from-amber-100 to-orange-100 text-amber-800 ring-4 ring-amber-50",
    badgeClass: "bg-amber-100 text-amber-800 ring-1 ring-amber-800/10",
  },
  bird: {
    emoji: "🦜",
    label: "Bird",
    iconClass:
      "bg-gradient-to-br from-emerald-100 to-lime-100 text-emerald-800 ring-4 ring-emerald-50",
    badgeClass: "bg-emerald-100 text-emerald-800 ring-1 ring-emerald-800/10",
  },
};

export function getSpeciesDisplay(species: PetSpecies): SpeciesDisplay {
  return SPECIES_DISPLAY[species];
}

export function formatPetAge(dobString: string | null): string {
  if (!dobString) {
    return "Age not specified";
  }

  const birthDate = new Date(dobString);
  if (isNaN(birthDate.getTime())) {
    return "Age not specified";
  }

  const today = new Date();
  let years = today.getFullYear() - birthDate.getFullYear();
  let months = today.getMonth() - birthDate.getMonth();
  const days = today.getDate() - birthDate.getDate();

  if (days < 0) {
    months -= 1;
  }
  if (months < 0) {
    years -= 1;
    months += 12;
  }

  if (years <= 0 && months <= 0) {
    const diffTime = Math.abs(today.getTime() - birthDate.getTime());
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
    return `${diffDays} day${diffDays === 1 ? "" : "s"} old`;
  }

  if (years <= 0) {
    return `${months} month${months === 1 ? "" : "s"} old`;
  }

  if (months === 0) {
    return `${years} year${years === 1 ? "" : "s"} old`;
  }

  return `${years} yr${years === 1 ? "" : "s"}, ${months} mo${months === 1 ? "" : "s"}`;
}

export function formatPetWeight(weightKg: number | null): string {
  if (weightKg === null || weightKg === undefined) {
    return "Not recorded";
  }
  return `${weightKg} kg`;
}
