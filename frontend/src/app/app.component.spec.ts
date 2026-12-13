import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting, HttpTestingController } from '@angular/common/http/testing';
import { AppComponent } from './app.component';
import { AdPulseService } from './services/adpulse.service';

describe('AppComponent', () => {
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AppComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('should create the AdPulse dashboard component', () => {
    const fixture = TestBed.createComponent(AppComponent);
    const app = fixture.componentInstance;
    expect(app).toBeTruthy();
  });

  it('should switch advertiser API key context', () => {
    const fixture = TestBed.createComponent(AppComponent);
    const app = fixture.componentInstance;
    const service = TestBed.inject(AdPulseService);

    app.switchAdvertiser('adpulse_nova_demo_key_2026');
    expect(service.getCurrentApiKey()).toBe('adpulse_nova_demo_key_2026');
    expect(app.selectedApiKey()).toBe('adpulse_nova_demo_key_2026');
  });

  it('should render the topbar title', () => {
    const fixture = TestBed.createComponent(AppComponent);
    fixture.detectChanges();

    // Flush initial demo-accounts & polling requests
    const reqs = httpMock.match(() => true);
    reqs.forEach((req) => req.flush([]));

    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('h1')?.textContent).toContain('AdPulse');
  });
});
