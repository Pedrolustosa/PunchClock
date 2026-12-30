export type GeolocationMode = 'Off' | 'Record' | 'Enforce';

export const GEOLOCATION_MODES: readonly GeolocationMode[] = ['Off', 'Record', 'Enforce'];

export type LocationStatus = 'Inside' | 'Outside' | 'LowAccuracy' | 'NotCollected';

export type ReviewStatus = Exclude<LocationStatus, 'NotCollected'>;

export const REVIEW_STATUSES: readonly ReviewStatus[] = ['Inside', 'Outside', 'LowAccuracy'];

export const LOCATION_ERROR_CODES = [
  'LocationRequired',
  'LocationNoticeRequired',
  'LocationLowAccuracy',
  'LocationOutsideSite',
] as const;

export type LocationErrorCode = (typeof LOCATION_ERROR_CODES)[number];

export interface GeolocationSettings {
  mode: GeolocationMode;
  noticeVersion: number;
  acknowledged: boolean;
  maxAccuracyMeters: number;
}

export interface WorkSite {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
  radiusMeters: number;
  isActive: boolean;
}

export interface WorkSiteRequest {
  name: string;
  latitude: number;
  longitude: number;
  radiusMeters: number;
  isActive: boolean;
}

export interface DevicePosition {
  latitude: number;
  longitude: number;
  accuracyMeters: number;
}

export type DeviceLocationFailure = 'denied' | 'unavailable' | 'timeout' | 'unsupported';

export type DeviceLocationResult =
  | { position: DevicePosition }
  | { failure: DeviceLocationFailure };

export interface PunchLocationItem {
  punchId: string;
  userId: string;
  employeeName: string;
  workDate: string;
  punchedAt: string;
  localTime: string;
  punchType: string;
  status: LocationStatus;
  siteName: string | null;
  distanceMeters: number | null;
  accuracyMeters: number | null;
  latitude: number | null;
  longitude: number | null;
}

export interface PagedPunchLocations {
  dateFrom: string;
  dateTo: string;
  items: PunchLocationItem[];
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
}

export interface PunchLocationParams {
  from: string | null;
  to: string | null;
  userId: string | null;
  status: ReviewStatus | null;
  page: number;
  pageSize: number;
}

export interface PurgeResult {
  count: number;
}
