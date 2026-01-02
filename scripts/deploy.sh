#!/bin/bash
# Deploy script for AWS infrastructure

set -e

echo "=========================================="
echo "SysMonitor AWS Deployment"
echo "=========================================="

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TERRAFORM_DIR="$SCRIPT_DIR/../infrastructure/terraform"

# Default values
ENVIRONMENT="${ENVIRONMENT:-development}"
AWS_REGION="${AWS_REGION:-us-east-1}"

print_usage() {
    echo "Usage: $0 <command> [options]"
    echo ""
    echo "Commands:"
    echo "  init      Initialize Terraform"
    echo "  plan      Plan infrastructure changes"
    echo "  apply     Apply infrastructure changes"
    echo "  destroy   Destroy infrastructure"
    echo "  output    Show Terraform outputs"
    echo ""
    echo "Environment variables:"
    echo "  ENVIRONMENT    Environment name (default: development)"
    echo "  AWS_REGION     AWS region (default: us-east-1)"
    echo "  TF_VAR_db_password  Database password (required for apply)"
}

check_prerequisites() {
    if ! command -v terraform &> /dev/null; then
        echo "Error: Terraform not found. Please install Terraform 1.0+"
        exit 1
    fi
    
    if ! command -v aws &> /dev/null; then
        echo "Error: AWS CLI not found. Please install and configure AWS CLI"
        exit 1
    fi
    
    # Check AWS credentials
    if ! aws sts get-caller-identity &> /dev/null; then
        echo "Error: AWS credentials not configured. Run 'aws configure'"
        exit 1
    fi
}

cd "$TERRAFORM_DIR"

case "${1:-help}" in
    init)
        check_prerequisites
        echo "Initializing Terraform..."
        terraform init
        ;;
    plan)
        check_prerequisites
        echo "Planning infrastructure for $ENVIRONMENT..."
        terraform plan \
            -var-file="environments/${ENVIRONMENT}.tfvars" \
            -var="aws_region=$AWS_REGION"
        ;;
    apply)
        check_prerequisites
        if [ -z "$TF_VAR_db_password" ]; then
            echo "Error: TF_VAR_db_password environment variable is required"
            echo "Example: export TF_VAR_db_password='your-secure-password'"
            exit 1
        fi
        
        echo "Applying infrastructure for $ENVIRONMENT..."
        terraform apply \
            -var-file="environments/${ENVIRONMENT}.tfvars" \
            -var="aws_region=$AWS_REGION"
        ;;
    destroy)
        check_prerequisites
        echo "WARNING: This will destroy all infrastructure in $ENVIRONMENT!"
        read -p "Are you sure? (yes/no): " confirm
        if [ "$confirm" = "yes" ]; then
            terraform destroy \
                -var-file="environments/${ENVIRONMENT}.tfvars" \
                -var="aws_region=$AWS_REGION"
        else
            echo "Aborted."
        fi
        ;;
    output)
        terraform output
        ;;
    help|*)
        print_usage
        ;;
esac
