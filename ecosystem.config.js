
module.exports = {
  apps: [
    {
      name: "backend",
      cwd: "/home/ubuntu/PRIMER/backend",
      script: "/home/ubuntu/PRIMER/.venv/bin/python",
      args: "app.py",
      autorestart: true,
      max_restarts: 10,
      restart_delay: 3000
    },
    {
      name: "frontend",
      cwd: "/home/ubuntu/PRIMER/frontend",
      script: "npm",
      args: "run dev",
      autorestart: true
    }
  ]
};
