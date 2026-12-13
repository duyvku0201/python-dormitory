export class ApiError extends Error {
  constructor(message, status, code, details) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export class ApiClient {
  constructor(baseUrl, fetcher = globalThis.fetch.bind(globalThis)) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.fetcher = fetcher;
    this.csrfToken = null;
  }

  setCsrfToken(token) {
    this.csrfToken = token;
  }

  async request(path, { method = "GET", body, headers = {} } = {}) {
    const options = { method, credentials: "include", headers: { Accept: "application/json", ...headers } };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    if (!["GET", "HEAD", "OPTIONS"].includes(method.toUpperCase()) && this.csrfToken) {
      options.headers["X-CSRF-Token"] = this.csrfToken;
    }
    let response;
    try {
      response = await this.fetcher(`${this.baseUrl}${path}`, options);
    } catch (error) {
      throw new ApiError("Không thể kết nối máy chủ. Vui lòng thử lại.", 0, "network_error", null);
    }
    let data = null;
    if (response.status !== 204) {
      try {
        data = await response.json();
      } catch (error) {
        throw new ApiError("Máy chủ trả về dữ liệu không hợp lệ.", response.status, "invalid_response", null);
      }
    }
    if (!response.ok) {
      const error = data?.error;
      throw new ApiError(error?.message || "Yêu cầu không thành công.", response.status, error?.code || "http_error", error?.details);
    }
    return data;
  }
}
