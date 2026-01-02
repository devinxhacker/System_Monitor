# Development environment configuration
aws_region         = "us-east-1"
environment        = "development"
project_name       = "sysmonitor"
vpc_cidr           = "10.0.0.0/16"
availability_zones = ["us-east-1a", "us-east-1b"]

# Instance Configuration
ec2_instance_type = "t3.medium"
db_instance_class = "db.t3.medium"

# Database
db_name     = "sysmonitor"
db_username = "sysmonitor"
# db_password should be provided via environment variable: TF_VAR_db_password

# Auto Scaling
backend_min_capacity = 2
backend_max_capacity = 6

# SSH Access (update with your IP)
ssh_key_name      = "sysmonitor-dev-key"
allowed_ssh_cidrs = ["0.0.0.0/0"] # Restrict this in production!
