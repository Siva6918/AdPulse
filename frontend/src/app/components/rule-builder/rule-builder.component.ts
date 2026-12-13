import { Component, EventEmitter, Input, OnChanges, Output, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { AlertRule, AlertRulePayload, RuleConditions } from '../../models/adpulse.models';

@Component({
  selector: 'app-rule-builder',
  standalone: true,
  imports: [CommonModule, ReactiveFormsModule],
  template: `
    <div class="rule-builder-card">
      <div class="builder-header">
        <h3>{{ editingRule ? 'Edit Alert Rule' : 'Create JSON Alert Rule' }}</h3>
        @if (editingRule) {
          <button type="button" class="btn-secondary" (click)="cancelEdit.emit()">
            Cancel Edit
          </button>
        }
      </div>

      <form [formGroup]="form" (ngSubmit)="submitForm()" class="rule-form">
        <div class="form-grid">
          <label class="field">
            <span>Rule Name *</span>
            <input
              type="text"
              formControlName="name"
              placeholder="e.g. Early Budget Burn > 85%"
            />
          </label>

          <label class="field">
            <span>Severity</span>
            <select formControlName="severity">
              <option value="info">Info</option>
              <option value="warning">Warning</option>
              <option value="critical">Critical</option>
            </select>
          </label>

          <label class="field">
            <span>Condition Logic</span>
            <select formControlName="logic">
              <option value="OR">OR (any condition matches)</option>
              <option value="AND">AND (all enabled conditions match)</option>
            </select>
          </label>
        </div>

        <label class="field">
          <span>Description</span>
          <input
            type="text"
            formControlName="description"
            placeholder="Optional context for operators"
          />
        </label>

        <div class="conditions-box">
          <div class="cond-row">
            <label class="checkbox-label">
              <input type="checkbox" formControlName="enableBudgetPacing" />
              <strong>Budget Pacing (&gt; threshold)</strong>
            </label>
            @if (form.value.enableBudgetPacing) {
              <div class="cond-inputs">
                <label>
                  Threshold (0.1 - 2.0)
                  <input type="number" step="0.05" formControlName="budgetThreshold" />
                </label>
                <label>
                  Before Hour UTC (optional 0-23)
                  <input type="number" min="0" max="23" formControlName="beforeHourUtc" />
                </label>
              </div>
            }
          </div>

          <div class="cond-row">
            <label class="checkbox-label">
              <input type="checkbox" formControlName="enableCpaMult" />
              <strong>CPA Exceeds Target Multiplier</strong>
            </label>
            @if (form.value.enableCpaMult) {
              <div class="cond-inputs">
                <label>
                  Target CPA Multiplier (e.g. 1.3)
                  <input type="number" step="0.1" formControlName="cpaMultiplier" />
                </label>
              </div>
            }
          </div>

          <div class="cond-row">
            <label class="checkbox-label">
              <input type="checkbox" formControlName="enableCtrDrop" />
              <strong>CTR Drop vs Rolling Baseline</strong>
            </label>
            @if (form.value.enableCtrDrop) {
              <div class="cond-inputs">
                <label>
                  Drop % (e.g. 25)
                  <input type="number" step="1" formControlName="ctrDropPct" />
                </label>
                <label>
                  Lookback Hours
                  <input type="number" min="1" max="168" formControlName="ctrLookbackHours" />
                </label>
              </div>
            }
          </div>
        </div>

        <label class="field">
          <span>Recommended Action *</span>
          <input
            type="text"
            formControlName="recommendedAction"
            placeholder="e.g. Lower bids by 15% and switch to standard delivery"
          />
        </label>

        <div class="preview-box">
          <span class="preview-label">Structured JSON Rule Preview (safe, no eval):</span>
          <pre>{{ jsonPreview | json }}</pre>
        </div>

        @if (validationError) {
          <p class="error-msg">{{ validationError }}</p>
        }

        <div class="form-actions">
          <button type="submit" class="btn-primary" [disabled]="form.invalid">
            {{ editingRule ? 'Save Rule Changes' : 'Create Alert Rule' }}
          </button>
        </div>
      </form>
    </div>
  `,
  styles: [
    `
      .rule-builder-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 1.25rem;
      }
      .builder-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 1rem;
      }
      .builder-header h3 {
        margin: 0;
        font-size: 1.05rem;
        color: #0f172a;
      }
      .rule-form {
        display: flex;
        flex-direction: column;
        gap: 0.9rem;
      }
      .form-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 0.75rem;
      }
      .field {
        display: flex;
        flex-direction: column;
        gap: 0.3rem;
        font-size: 0.85rem;
        color: #334155;
      }
      .field input,
      .field select,
      .cond-inputs input {
        padding: 0.5rem 0.65rem;
        border: 1px solid #cbd5e1;
        border-radius: 8px;
        font-size: 0.88rem;
      }
      .conditions-box {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        padding: 0.85rem;
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
      }
      .cond-row {
        display: flex;
        flex-direction: column;
        gap: 0.45rem;
      }
      .checkbox-label {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        font-size: 0.88rem;
        color: #0f172a;
        cursor: pointer;
      }
      .cond-inputs {
        display: flex;
        gap: 1rem;
        flex-wrap: wrap;
        padding-left: 1.5rem;
      }
      .cond-inputs label {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        font-size: 0.8rem;
        color: #475569;
      }
      .preview-box {
        background: #0f172a;
        color: #e2e8f0;
        border-radius: 8px;
        padding: 0.75rem;
        font-size: 0.78rem;
      }
      .preview-label {
        display: block;
        color: #94a3b8;
        margin-bottom: 0.35rem;
      }
      .preview-box pre {
        margin: 0;
        overflow-x: auto;
      }
      .error-msg {
        color: #b91c1c;
        font-size: 0.85rem;
        margin: 0;
      }
      .form-actions {
        display: flex;
        justify-content: flex-end;
      }
      .btn-primary {
        background: #2563eb;
        color: #ffffff;
        border: none;
        padding: 0.55rem 1.1rem;
        border-radius: 8px;
        font-weight: 600;
        cursor: pointer;
      }
      .btn-primary:disabled {
        opacity: 0.5;
        cursor: not-allowed;
      }
      .btn-secondary {
        background: #f1f5f9;
        color: #334155;
        border: 1px solid #cbd5e1;
        padding: 0.4rem 0.8rem;
        border-radius: 8px;
        cursor: pointer;
      }
    `,
  ],
})
export class RuleBuilderComponent implements OnChanges {
  private readonly fb = inject(FormBuilder);

  @Input() editingRule: AlertRule | null = null;
  @Output() saveRule = new EventEmitter<AlertRulePayload>();
  @Output() cancelEdit = new EventEmitter<void>();

  validationError = '';

  readonly form = this.fb.group({
    name: ['', [Validators.required, Validators.minLength(2)]],
    description: [''],
    severity: ['warning' as 'info' | 'warning' | 'critical', Validators.required],
    logic: ['OR' as 'AND' | 'OR', Validators.required],
    enableBudgetPacing: [true],
    budgetThreshold: [0.85],
    beforeHourUtc: [14 as number | null],
    enableCpaMult: [false],
    cpaMultiplier: [1.3],
    enableCtrDrop: [false],
    ctrDropPct: [25],
    ctrLookbackHours: [6],
    recommendedAction: [
      'Reduce bids by 15% and review top-spending search terms.',
      [Validators.required, Validators.minLength(3)],
    ],
  });

  ngOnChanges(): void {
    if (this.editingRule) {
      const c = this.editingRule.conditions;
      this.form.patchValue({
        name: this.editingRule.name,
        description: this.editingRule.description,
        severity: this.editingRule.severity,
        logic: c.logic ?? 'OR',
        enableBudgetPacing: !!c.budget_pacing_gt,
        budgetThreshold: c.budget_pacing_gt?.threshold ?? 0.85,
        beforeHourUtc: c.budget_pacing_gt?.before_hour_utc ?? null,
        enableCpaMult: !!c.cpa_gt_target_mult,
        cpaMultiplier: c.cpa_gt_target_mult?.multiplier ?? 1.3,
        enableCtrDrop: !!c.ctr_drop_pct,
        ctrDropPct: c.ctr_drop_pct?.drop_pct ?? 25,
        ctrLookbackHours: c.ctr_drop_pct?.lookback_hours ?? 6,
        recommendedAction: this.editingRule.recommended_action,
      });
    }
  }

  get jsonPreview(): RuleConditions {
    const v = this.form.getRawValue();
    const conditions: RuleConditions = {
      logic: v.logic ?? 'OR',
    };
    if (v.enableBudgetPacing) {
      conditions.budget_pacing_gt = {
        threshold: Number(v.budgetThreshold ?? 0.85),
        before_hour_utc:
          v.beforeHourUtc !== null && v.beforeHourUtc !== undefined && String(v.beforeHourUtc) !== ''
            ? Number(v.beforeHourUtc)
            : null,
      };
    }
    if (v.enableCpaMult) {
      conditions.cpa_gt_target_mult = {
        multiplier: Number(v.cpaMultiplier ?? 1.3),
      };
    }
    if (v.enableCtrDrop) {
      conditions.ctr_drop_pct = {
        drop_pct: Number(v.ctrDropPct ?? 25),
        lookback_hours: Number(v.ctrLookbackHours ?? 6),
      };
    }
    return conditions;
  }

  submitForm(): void {
    this.validationError = '';
    const conditions = this.jsonPreview;
    if (
      !conditions.budget_pacing_gt &&
      !conditions.cpa_gt_target_mult &&
      !conditions.ctr_drop_pct
    ) {
      this.validationError = 'Enable at least one monitoring condition.';
      return;
    }

    const v = this.form.getRawValue();
    this.saveRule.emit({
      name: v.name ?? '',
      description: v.description ?? '',
      severity: v.severity ?? 'warning',
      is_active: this.editingRule ? this.editingRule.is_active : true,
      conditions,
      recommended_action: v.recommendedAction ?? '',
    });

    if (!this.editingRule) {
      this.form.patchValue({ name: '', description: '' });
    }
  }
}
