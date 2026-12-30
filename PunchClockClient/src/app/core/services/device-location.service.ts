import { Injectable } from '@angular/core';
import { DeviceLocationFailure, DeviceLocationResult } from '../models/geolocation.model';

const POSITION_OPTIONS: PositionOptions = {
  enableHighAccuracy: true,
  timeout: 10000,
  maximumAge: 0,
};

function failureOf(error: GeolocationPositionError): DeviceLocationFailure {
  switch (error.code) {
    case error.PERMISSION_DENIED:
      return 'denied';
    case error.TIMEOUT:
      return 'timeout';
    default:
      return 'unavailable';
  }
}

@Injectable({ providedIn: 'root' })
export class DeviceLocationService {
  getCurrentPosition(): Promise<DeviceLocationResult> {
    const geolocation = typeof navigator === 'undefined' ? undefined : navigator.geolocation;
    if (!geolocation) {
      return Promise.resolve({ failure: 'unsupported' });
    }
    return new Promise((resolve) => {
      geolocation.getCurrentPosition(
        (position) =>
          resolve({
            position: {
              latitude: position.coords.latitude,
              longitude: position.coords.longitude,
              accuracyMeters: position.coords.accuracy,
            },
          }),
        (error) => resolve({ failure: failureOf(error) }),
        POSITION_OPTIONS,
      );
    });
  }
}
