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

        stage('SonarQube Analysis') {
            steps {
                script {
                    def scannerHome = tool 'SonarScanner-CLI'

                    dir('source') {
                        withSonarQubeEnv('SonarQube-Local') {
                            sh """
                                "${scannerHome}/bin/sonar-scanner" \
                                -Dsonar.projectKey=devops-ci-cd \
                                -Dsonar.sources=app/src \
                                -Dsonar.tests=app/tests \
                                -Dsonar.exclusions=**/node_modules/** \
                                -Dsonar.sourceEncoding=UTF-8
                            """
                        }
                    }
                }
            }
        }

        stage('Quality Gate') {
            steps {
                timeout(time: 10, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }
    }
}
