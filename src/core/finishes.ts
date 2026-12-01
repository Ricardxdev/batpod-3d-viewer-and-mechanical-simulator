import type { FinishId } from './types';

export interface FinishPresetSpec {
  readonly id: FinishId;
  readonly label: string;
  readonly subtitle: string;
  readonly swatchGradient: string;
  readonly armorColor: string;
  readonly armorMetalness: number;
  readonly armorRoughness: number;
  readonly carbonColor: string;
  readonly carbonMetalness: number;
  readonly carbonRoughness: number;
}

export const FINISH_PRESETS: Readonly<Record<FinishId, FinishPresetSpec>> = {
  stealth_black: {
    id: 'stealth_black',
    label: 'Stealth Black',
    subtitle: 'Ballistic Matte Ceramic',
    swatchGradient: 'linear-gradient(135deg, #272b32 0%, #0d0f13 100%)',
    armorColor: '#1b1e24',
    armorMetalness: 0.22,
    armorRoughness: 0.48,
    carbonColor: '#252931',
    carbonMetalness: 0.16,
    carbonRoughness: 0.42,
  },
  graphite_carbon: {
    id: 'graphite_carbon',
    label: 'Graphite Carbon',
    subtitle: 'Satin Woven Composite',
    swatchGradient: 'linear-gradient(135deg, #626b78 0%, #2f353e 100%)',
    armorColor: '#474f5c',
    armorMetalness: 0.42,
    armorRoughness: 0.34,
    carbonColor: '#363d47',
    carbonMetalness: 0.32,
    carbonRoughness: 0.38,
  },
  titanium_silver: {
    id: 'titanium_silver',
    label: 'Titanium Silver',
    subtitle: 'CNC Bead-Blasted Alloy',
    swatchGradient: 'linear-gradient(135deg, #dce2e8 0%, #8b95a0 100%)',
    armorColor: '#b7c0c9',
    armorMetalness: 0.80,
    armorRoughness: 0.27,
    carbonColor: '#7f8994',
    carbonMetalness: 0.66,
    carbonRoughness: 0.32,
  },
  tactical_slate: {
    id: 'tactical_slate',
    label: 'Tactical Slate',
    subtitle: 'Low-Observable Night Blue',
    swatchGradient: 'linear-gradient(135deg, #435770 0%, #1c2838 100%)',
    armorColor: '#314256',
    armorMetalness: 0.38,
    armorRoughness: 0.38,
    carbonColor: '#222f3f',
    carbonMetalness: 0.26,
    carbonRoughness: 0.42,
  },
};

export const ALL_FINISH_IDS: readonly FinishId[] = [
  'stealth_black',
  'graphite_carbon',
  'titanium_silver',
  'tactical_slate',
];
