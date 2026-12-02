pipeline {
    agent any

    stages {
        stage('Checkout Application') {
            steps {
                dir('source') {
                    git branch: 'Ánh',
                        url: 'https://github.com/Linh1310/Group17-DevOps-CI-CD-Pipeline.git'
                }
            }
        }

        stage('Install Dependencies') {
            steps {
                dir('source/app') {
                    sh 'npm ci'
                }
            }
        }

        stage('Unit Test') {
            steps {
                dir('source/app') {
                    sh 'npm test'
                }
            }
        }
    }
}
