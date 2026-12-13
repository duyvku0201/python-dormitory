export class AuthState {
  constructor(api) {
    this.api = api;
    this.user = null;
  }

  setSession(data) {
    this.user = data.user;
    this.api.setCsrfToken(data.csrf_token);
  }

  clear() {
    this.user = null;
    this.api.setCsrfToken(null);
  }

  async load() {
    try {
      this.setSession(await this.api.request("/auth/me"));
    } catch (error) {
      if (error.status !== 401) throw error;
      this.clear();
    }
    return this.user;
  }
}
