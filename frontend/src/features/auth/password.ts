// Keep these rules aligned with the server's signup password policy.
export function passwordRequirements(password: string) {
  const length = Array.from(password).length
  return [
    { id: 'length', label: '8–128 characters', met: length >= 8 && length <= 128 },
    { id: 'uppercase', label: 'Uppercase', met: /[A-Z]/.test(password) },
    { id: 'lowercase', label: 'Lowercase', met: /[a-z]/.test(password) },
    { id: 'number', label: 'Number', met: /[0-9]/.test(password) },
    {
      id: 'special',
      label: 'Special character',
      met: /[\x21-\x2f\x3a-\x40\x5b-\x60\x7b-\x7e]/.test(password),
    },
  ]
}
