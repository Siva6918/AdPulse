import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpHeaders } from '@angular/common/http';
import {
  BehaviorSubject,
  Observable,
  combineLatest,
  interval,
  of,
  startWith,
  switchMap,
  shareReplay,
  catchError,
} from 'rxjs';
import {
  AlertItem,
  AlertRule,
  AlertRulePayload,
  Campaign,
  DemoAccount,
  PacingOverview,
} from '../models/adpulse.models';

@Injectable({
  providedIn: 'root',
})
export class AdPulseService {
  private readonly http = inject(HttpClient);
  private readonly apiBase = this.resolveApiBase();

  private readonly apiKeySubject = new BehaviorSubject<string>('adpulse_acme_demo_key_2026');
  private readonly refreshTrigger$ = new BehaviorSubject<void>(undefined);

  readonly apiKey$ = this.apiKeySubject.asObservable();

  private readonly pollTick$ = combineLatest([
    this.apiKey$,
    this.refreshTrigger$,
    interval(15000).pipe(startWith(0)),
  ]);

  readonly campaigns$: Observable<Campaign[]> = this.pollTick$.pipe(
    switchMap(([apiKey]) =>
      this.http
        .get<Campaign[]>(`${this.apiBase}/api/campaigns`, {
          headers: this.buildHeaders(apiKey),
        })
        .pipe(catchError(() => of([])))
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  readonly pacing$: Observable<PacingOverview | null> = this.pollTick$.pipe(
    switchMap(([apiKey]) =>
      this.http
        .get<PacingOverview>(`${this.apiBase}/api/metrics/pacing`, {
          headers: this.buildHeaders(apiKey),
        })
        .pipe(catchError(() => of(null)))
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  readonly rules$: Observable<AlertRule[]> = this.pollTick$.pipe(
    switchMap(([apiKey]) =>
      this.http
        .get<AlertRule[]>(`${this.apiBase}/api/rules`, {
          headers: this.buildHeaders(apiKey),
        })
        .pipe(catchError(() => of([])))
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  readonly alerts$: Observable<AlertItem[]> = this.pollTick$.pipe(
    switchMap(([apiKey]) =>
      this.http
        .get<AlertItem[]>(`${this.apiBase}/api/alerts`, {
          headers: this.buildHeaders(apiKey),
        })
        .pipe(catchError(() => of([])))
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  private resolveApiBase(): string {
    const win = window as unknown as { __ADPULSE_API_URL__?: string };
    if (win.__ADPULSE_API_URL__) {
      return win.__ADPULSE_API_URL__;
    }
    if (window.location.port === '4200') {
      return 'http://localhost:8000';
    }
    return '';
  }

  private buildHeaders(apiKey?: string): HttpHeaders {
    return new HttpHeaders({
      'X-API-Key': apiKey ?? this.apiKeySubject.value,
    });
  }

  setApiKey(apiKey: string): void {
    this.apiKeySubject.next(apiKey.trim());
  }

  getCurrentApiKey(): string {
    return this.apiKeySubject.value;
  }

  triggerRefresh(): void {
    this.refreshTrigger$.next();
  }

  getDemoAccounts(): Observable<DemoAccount[]> {
    return this.http
      .get<DemoAccount[]>(`${this.apiBase}/api/advertisers/demo-accounts`)
      .pipe(catchError(() => of([])));
  }

  createRule(payload: AlertRulePayload): Observable<AlertRule> {
    return this.http.post<AlertRule>(`${this.apiBase}/api/rules`, payload, {
      headers: this.buildHeaders(),
    });
  }

  updateRule(ruleId: number, payload: Partial<AlertRulePayload>): Observable<AlertRule> {
    return this.http.patch<AlertRule>(`${this.apiBase}/api/rules/${ruleId}`, payload, {
      headers: this.buildHeaders(),
    });
  }

  deleteRule(ruleId: number): Observable<void> {
    return this.http.delete<void>(`${this.apiBase}/api/rules/${ruleId}`, {
      headers: this.buildHeaders(),
    });
  }

  updateAlertStatus(
    alertId: number,
    status: 'open' | 'acknowledged' | 'resolved'
  ): Observable<AlertItem> {
    return this.http.patch<AlertItem>(
      `${this.apiBase}/api/alerts/${alertId}`,
      { status },
      { headers: this.buildHeaders() }
    );
  }

  runManualIngestion(): Observable<{ ingested_records: number; alerts_triggered: number }> {
    return this.http.post<{ ingested_records: number; alerts_triggered: number }>(
      `${this.apiBase}/api/ingest/run`,
      {},
      { headers: this.buildHeaders() }
    );
  }
}
