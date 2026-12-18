// Command fake-browser is a headless browser double for Windows e2e tests.
// It appends its arguments to E2E_BROWSER_LOG and exits.
package main

import (
	"os"
	"strings"
)

func main() {
	path := strings.TrimSpace(os.Getenv("E2E_BROWSER_LOG"))
	if path == "" {
		os.Exit(2)
	}
	f, err := os.OpenFile(path, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o600)
	if err != nil {
		os.Exit(2)
	}
	defer f.Close()
	_, _ = f.WriteString(strings.Join(os.Args[1:], " ") + "\n")
}
