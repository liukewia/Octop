# Mocking downstream APIs in unit tests

When mocking a downstream API, preserve the constraints between key arguments and return values that affect the business decision under test. Never return data the real API could not return for those arguments, except in fault injection tests.

For example, if the API guarantees exact status filtering, a query for `status=active` must not return a `disabled` record. A fault injection test may return that record to verify how the caller handles a broken filtering guarantee.
