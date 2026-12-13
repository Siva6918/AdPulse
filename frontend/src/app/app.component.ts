import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { AdPulseService } from './services/adpulse.service';
import {
  AlertItem,
  AlertRule,
  AlertRulePayload,
  DemoAccount,
} from './models/adpulse.models';
import { PacingChartComponent } from './components/pacing-chart/pacing-chart.component';
import { RuleBuilderComponent } from './components/rule-builder/rule-builder.component';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    PacingChartComponent,
    RuleBuilderComponent,
  ],
  templateUrl: './app.component.html',
  styleUrl: './app.component.css',
})
export class AppComponent implements OnInit {
  private readonly adPulse = inject(AdPulseService);

  readonly campaigns$ = this.adPulse.campaigns$;
  readonly pacing$ = this.adPulse.pacing$;
  readonly rules$ = this.adPulse.rules$;
  readonly alerts$ = this.adPulse.alerts$;

  readonly demoAccounts = signal<DemoAccount[]>([]);
  readonly selectedApiKey = signal<string>(this.adPulse.getCurrentApiKey());
  readonly editingRule = signal<AlertRule | null>(null);
  readonly statusMessage = signal<string>('');

  ngOnInit(): void {
    this.adPulse.getDemoAccounts().subscribe((accounts) => {
      this.demoAccounts.set(accounts);
      if (accounts.length > 0 && !accounts.some((a) => a.api_key === this.selectedApiKey())) {
        this.switchAdvertiser(accounts[0].api_key);
      }
    });
  }

  switchAdvertiser(apiKey: string): void {
    this.selectedApiKey.set(apiKey);
    this.editingRule.set(null);
    this.adPulse.setApiKey(apiKey);
    this.statusMessage.set('Switched advertiser context.');
  }

  triggerIngest(): void {
    this.adPulse.runManualIngestion().subscribe({
      next: (res) => {
        this.statusMessage.set(
          `Ingested ${res.ingested_records} metrics, triggered ${res.alerts_triggered} new alerts.`
        );
        this.adPulse.triggerRefresh();
      },
      error: () => this.statusMessage.set('Ingestion failed — check API connection.'),
    });
  }

  handleSaveRule(payload: AlertRulePayload): void {
    const editing = this.editingRule();
    if (editing) {
      this.adPulse.updateRule(editing.id, payload).subscribe(() => {
        this.editingRule.set(null);
        this.statusMessage.set(`Updated rule "${payload.name}".`);
        this.adPulse.triggerRefresh();
      });
    } else {
      this.adPulse.createRule(payload).subscribe(() => {
        this.statusMessage.set(`Created rule "${payload.name}".`);
        this.adPulse.triggerRefresh();
      });
    }
  }

  toggleRule(rule: AlertRule): void {
    this.adPulse.updateRule(rule.id, { is_active: !rule.is_active }).subscribe(() => {
      this.adPulse.triggerRefresh();
    });
  }

  deleteRule(rule: AlertRule): void {
    this.adPulse.deleteRule(rule.id).subscribe(() => {
      this.statusMessage.set(`Deleted rule "${rule.name}".`);
      this.adPulse.triggerRefresh();
    });
  }

  updateAlertStatus(alert: AlertItem, status: 'acknowledged' | 'resolved'): void {
    this.adPulse.updateAlertStatus(alert.id, status).subscribe(() => {
      this.adPulse.triggerRefresh();
    });
  }
}
